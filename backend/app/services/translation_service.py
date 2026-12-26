"""Multilingual translation and timed SRT subtitle generation service."""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.agents.base import BaseTranslationProvider
from app.agents.gemini_gateway import GeminiTranslationProvider
from app.core.config import Settings, get_settings
from app.models.enums import StoryApprovalStatus, UserRole
from app.models.media import Subtitle
from app.models.project import Project
from app.models.scene import Scene
from app.models.story import Story
from app.models.usage import UsageRecord
from app.models.user import User
from app.schemas.phase4 import (
    SubtitleManualCreateRequest,
    SubtitleResponse,
    TranslationGenerateRequest,
    TranslationGenerateResponse,
    TranslationOverviewResponse,
)
from app.schemas.story import StoryResponse
from app.services.gcs_service import GCSStorageService
from app.services.project_service import ProjectAccessDeniedError, ProjectNotFoundError
from app.services.story_service import StoryNotFoundError


def _authorize_project(db: Session, project_id: UUID, current_user: User) -> Project:
    project = db.scalar(select(Project).where(Project.id == project_id))
    if project is None:
        raise ProjectNotFoundError("Project not found.")
    if project.owner_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise ProjectAccessDeniedError("You do not have permission to access this project.")
    return project


def _format_srt_timestamp(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hours, rem = divmod(ms_total, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def build_srt_from_lines(lines: list[tuple[int, str, int]]) -> str:
    """Build valid SRT subtitle file content from (scene_number, text, duration_seconds)."""
    blocks: list[str] = []
    cursor = 0.0
    for idx, (_, text, duration) in enumerate(lines, start=1):
        start_ts = _format_srt_timestamp(cursor)
        end_ts = _format_srt_timestamp(cursor + max(2, duration))
        cursor += max(2, duration)
        blocks.append(f"{idx}\n{start_ts} --> {end_ts}\n{text.strip()}")
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def _subtitle_to_response(sub: Subtitle, gcs: GCSStorageService) -> SubtitleResponse:
    signed = gcs.generate_signed_url(sub.gcs_uri) if sub.gcs_uri else None
    return SubtitleResponse.model_validate(sub).model_copy(update={"signed_url": signed})


async def generate_translations(
    db: Session,
    current_user: User,
    payload: TranslationGenerateRequest,
    *,
    translation_provider: BaseTranslationProvider | None = None,
    gcs_service: GCSStorageService | None = None,
    settings: Settings | None = None,
) -> TranslationGenerateResponse:
    """Translate source screenplay into English, Hindi, and Kannada + generate SRT subtitles."""
    cfg = settings or get_settings()
    gcs = gcs_service or GCSStorageService(cfg)
    provider = translation_provider or GeminiTranslationProvider(cfg)
    project = _authorize_project(db, payload.project_id, current_user)

    if payload.story_id:
        base_story = db.scalar(
            select(Story)
            .options(selectinload(Story.sources))
            .where(Story.id == payload.story_id, Story.project_id == project.id)
        )
    else:
        base_story = db.scalar(
            select(Story)
            .options(selectinload(Story.sources))
            .where(Story.project_id == project.id)
            .order_by(Story.is_approved_for_video.desc(), Story.version.desc())
        )

    if base_story is None:
        raise StoryNotFoundError("No source story found for translation.")

    scenes = list(
        db.scalars(
            select(Scene)
            .where(Scene.project_id == project.id)
            .order_by(Scene.scene_number.asc())
        ).all()
    )
    scene_pairs = [(s.scene_number, s.narration_text) for s in scenes]
    scene_durations = {s.scene_number: s.duration_seconds for s in scenes}

    created_stories: list[Story] = []
    created_subtitles: list[Subtitle] = []
    max_version = (
        db.scalar(select(func.max(Story.version)).where(Story.project_id == project.id)) or 0
    )

    for target_lang_enum in payload.target_languages:
        target_lang = target_lang_enum.value
        if target_lang == base_story.language:
            # Generate SRT directly for the primary language from existing scene narrations.
            if scenes:
                srt_text = build_srt_from_lines(
                    [(s.scene_number, s.narration_text, s.duration_seconds) for s in scenes]
                )
            else:
                srt_text = build_srt_from_lines([(1, base_story.logline or base_story.title, 6)])

            gcs_uri: str | None = None
            if cfg.gcs_configured:
                gcs_uri = gcs.upload_bytes(
                    object_path=f"projects/{project.id}/subtitles/{target_lang}.srt",
                    data=srt_text.encode("utf-8"),
                    content_type="application/x-subrip",
                )
            sub_row = Subtitle(
                project_id=project.id,
                language=target_lang,
                format="srt",
                content=srt_text,
                gcs_uri=gcs_uri,
            )
            db.add(sub_row)
            created_subtitles.append(sub_row)
            continue

        translated = await provider.translate_script(
            title=base_story.title,
            logline=base_story.logline,
            screenplay_markdown=base_story.screenplay_markdown,
            moral_takeaway=base_story.moral_takeaway,
            source_language=base_story.language,
            target_language=target_lang,
            scene_narrations=scene_pairs,
        )

        max_version += 1
        loc_story = Story(
            project_id=project.id,
            version=max_version,
            language=target_lang,
            title=translated.title,
            logline=translated.logline,
            screenplay_markdown=translated.screenplay_markdown,
            moral_takeaway=translated.moral_takeaway,
            accuracy_review_status=StoryApprovalStatus.PENDING_REVIEW,
            is_approved_for_video=base_story.is_approved_for_video,
        )
        db.add(loc_story)
        created_stories.append(loc_story)

        if translated.scene_narrations:
            srt_lines = [
                (
                    line.scene_number,
                    line.translated_narration,
                    scene_durations.get(line.scene_number, 6),
                )
                for line in sorted(translated.scene_narrations, key=lambda x: x.scene_number)
            ]
        else:
            srt_lines = [(1, translated.logline or translated.title, 6)]

        srt_content = build_srt_from_lines(srt_lines)
        sub_gcs_uri: str | None = None
        if cfg.gcs_configured:
            sub_gcs_uri = gcs.upload_bytes(
                object_path=f"projects/{project.id}/subtitles/{target_lang}.srt",
                data=srt_content.encode("utf-8"),
                content_type="application/x-subrip",
            )
        sub_row = Subtitle(
            project_id=project.id,
            language=target_lang,
            format="srt",
            content=srt_content,
            gcs_uri=sub_gcs_uri,
        )
        db.add(sub_row)
        created_subtitles.append(sub_row)

        cost = Decimal("0.0100")
        db.add(
            UsageRecord(
                user_id=project.owner_id,
                project_id=project.id,
                service_name="gemini_api",
                operation_type="translation",
                model_id=cfg.gemini_story_model,
                units=Decimal("1.0000"),
                unit_label="language",
                estimated_cost_usd=cost,
                metadata_json={"target_language": target_lang},
            )
        )
        project.estimated_cost_usd = project.estimated_cost_usd + cost

    project.current_step = max(project.current_step, 4)
    db.commit()

    refreshed_stories = [
        db.scalar(
            select(Story).options(selectinload(Story.sources)).where(Story.id == s.id)
        )
        for s in created_stories
    ]
    for sub in created_subtitles:
        db.refresh(sub)

    return TranslationGenerateResponse(
        project_id=project.id,
        translated_stories=[StoryResponse.model_validate(s) for s in refreshed_stories if s],
        subtitles=[_subtitle_to_response(sub, gcs) for sub in created_subtitles],
    )


def create_manual_subtitle(
    db: Session,
    current_user: User,
    payload: SubtitleManualCreateRequest,
    *,
    gcs_service: GCSStorageService | None = None,
    settings: Settings | None = None,
) -> SubtitleResponse:
    cfg = settings or get_settings()
    gcs = gcs_service or GCSStorageService(cfg)
    project = _authorize_project(db, payload.project_id, current_user)

    gcs_uri: str | None = None
    if cfg.gcs_configured:
        gcs_uri = gcs.upload_bytes(
            object_path=f"projects/{project.id}/subtitles/{payload.language.value}.{payload.format}",
            data=payload.content.encode("utf-8"),
            content_type="application/x-subrip",
        )

    sub = Subtitle(
        project_id=project.id,
        language=payload.language.value,
        format=payload.format,
        content=payload.content,
        gcs_uri=gcs_uri,
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return _subtitle_to_response(sub, gcs)


def list_translations_and_subtitles(
    db: Session,
    project_id: UUID,
    current_user: User,
    *,
    gcs_service: GCSStorageService | None = None,
) -> TranslationOverviewResponse:
    project = _authorize_project(db, project_id, current_user)
    gcs = gcs_service or GCSStorageService()

    stories = list(
        db.scalars(
            select(Story)
            .options(selectinload(Story.sources))
            .where(Story.project_id == project.id)
            .order_by(Story.version.desc())
        ).all()
    )
    subtitles = list(
        db.scalars(
            select(Subtitle)
            .where(Subtitle.project_id == project.id)
            .order_by(Subtitle.created_at.desc())
        ).all()
    )
    return TranslationOverviewResponse(
        project_id=project.id,
        stories=[StoryResponse.model_validate(s) for s in stories],
        subtitles=[_subtitle_to_response(sub, gcs) for sub in subtitles],
    )
