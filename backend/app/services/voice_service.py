"""Voice narration generation service using Gemini 3.8 Flash TTS and GCS archival."""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.base import BaseVoiceProvider
from app.agents.gemini_gateway import GeminiVoiceProvider
from app.core.config import Settings, get_settings
from app.models.enums import UserRole
from app.models.media import Narration
from app.models.project import Project
from app.models.scene import Scene
from app.models.story import Story
from app.models.usage import UsageRecord
from app.models.user import User
from app.schemas.phase4 import NarrationListResponse, NarrationResponse, VoiceGenerateRequest
from app.services.gcs_service import GCSStorageService
from app.services.project_service import ProjectAccessDeniedError, ProjectNotFoundError


class VoiceInputError(Exception):
    """Raised when no narration text is available to synthesize."""


def _authorize_project(db: Session, project_id: UUID, current_user: User) -> Project:
    project = db.scalar(select(Project).where(Project.id == project_id))
    if project is None:
        raise ProjectNotFoundError("Project not found.")
    if project.owner_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise ProjectAccessDeniedError("You do not have permission to access this project.")
    return project


def _narration_to_response(narr: Narration, gcs: GCSStorageService) -> NarrationResponse:
    signed = gcs.generate_signed_url(narr.gcs_uri) if narr.gcs_uri else None
    return NarrationResponse.model_validate(narr).model_copy(
        update={"signed_audio_url": signed}
    )


async def generate_voice_narration(
    db: Session,
    current_user: User,
    payload: VoiceGenerateRequest,
    *,
    voice_provider: BaseVoiceProvider | None = None,
    gcs_service: GCSStorageService | None = None,
    settings: Settings | None = None,
) -> NarrationResponse:
    """Synthesize narration audio via Voice Agent, upload to GCS, and persist Narration row."""
    cfg = settings or get_settings()
    gcs = gcs_service or GCSStorageService(cfg)
    provider = voice_provider or GeminiVoiceProvider(cfg)
    project = _authorize_project(db, payload.project_id, current_user)

    script_text = payload.custom_text.strip() if payload.custom_text else ""
    if not script_text and payload.scene_id:
        scene = db.scalar(
            select(Scene).where(Scene.id == payload.scene_id, Scene.project_id == project.id)
        )
        if scene:
            script_text = scene.narration_text.strip()

    if not script_text:
        lang_story = db.scalar(
            select(Story)
            .where(Story.project_id == project.id, Story.language == payload.language.value)
            .order_by(Story.version.desc())
        )
        if lang_story:
            script_text = lang_story.screenplay_markdown.strip()

    if not script_text:
        scenes = list(
            db.scalars(
                select(Scene).where(Scene.project_id == project.id).order_by(Scene.scene_number.asc())
            ).all()
        )
        script_text = " ".join(s.narration_text.strip() for s in scenes)

    if not script_text:
        raise VoiceInputError(
            "No narration text or screenplay found. Provide custom_text, scenes, or a story script first."
        )

    audio_bytes, mime_type, duration_seconds = await provider.synthesize_speech(
        text=script_text,
        language=payload.language.value,
        voice_name=payload.voice_name,
        style_hint=payload.style_hint,
    )

    ext = "wav" if "wav" in mime_type else "mp3"
    narration_id = uuid4()
    gcs_uri: str | None = None
    if cfg.gcs_configured:
        gcs_uri = gcs.upload_bytes(
            object_path=f"projects/{project.id}/narrations/{payload.language.value}/{narration_id}.{ext}",
            data=audio_bytes,
            content_type=mime_type,
        )

    narration = Narration(
        id=narration_id,
        project_id=project.id,
        scene_id=payload.scene_id,
        language=payload.language.value,
        voice_name=payload.voice_name,
        script_text=script_text,
        duration_seconds=duration_seconds,
        gcs_uri=gcs_uri,
        status="completed",
    )
    db.add(narration)

    cost = Decimal("0.0150")
    db.add(
        UsageRecord(
            user_id=project.owner_id,
            project_id=project.id,
            service_name="gemini_tts",
            operation_type="voice_narration",
            model_id="gemini-3.8-flash-tts",
            units=Decimal(str(duration_seconds or 1)),
            unit_label="seconds",
            estimated_cost_usd=cost,
            metadata_json={"language": payload.language.value, "voice": payload.voice_name},
        )
    )
    project.estimated_cost_usd = project.estimated_cost_usd + cost
    project.current_step = max(project.current_step, 11)

    db.commit()
    db.refresh(narration)
    return _narration_to_response(narration, gcs)


def list_project_narrations(
    db: Session,
    project_id: UUID,
    current_user: User,
    *,
    gcs_service: GCSStorageService | None = None,
) -> NarrationListResponse:
    project = _authorize_project(db, project_id, current_user)
    gcs = gcs_service or GCSStorageService()
    rows = list(
        db.scalars(
            select(Narration)
            .where(Narration.project_id == project.id)
            .order_by(Narration.created_at.desc())
        ).all()
    )
    return NarrationListResponse(
        project_id=project.id,
        narrations=[_narration_to_response(n, gcs) for n in rows],
    )
