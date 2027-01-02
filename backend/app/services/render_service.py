"""Final video assembly service uniting Veo clips, voice narration, BGM, and subtitles via FFmpeg."""

from __future__ import annotations

import tempfile
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.enums import GeneratedVideoType, ProjectStatus, QAStatus, UserRole
from app.models.media import Narration, Subtitle
from app.models.project import Project
from app.models.usage import UsageRecord
from app.models.user import User
from app.models.video import GeneratedVideo
from app.schemas.phase4 import GeneratedVideoResponse, RenderOverviewResponse, RenderRequest
from app.services.ffmpeg_service import FFmpegEditingService
from app.services.gcs_service import GCSStorageError, GCSStorageService
from app.services.project_service import ProjectAccessDeniedError, ProjectNotFoundError


class RenderPreconditionError(Exception):
    """Raised when required clips or GCS bucket configuration are missing for rendering."""


def _authorize_project(db: Session, project_id: UUID, current_user: User) -> Project:
    project = db.scalar(select(Project).where(Project.id == project_id))
    if project is None:
        raise ProjectNotFoundError("Project not found.")
    if project.owner_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise ProjectAccessDeniedError("You do not have permission to access this project.")
    return project


def _video_to_response(vid: GeneratedVideo, gcs: GCSStorageService) -> GeneratedVideoResponse:
    signed = gcs.generate_signed_url(vid.gcs_uri) if vid.gcs_uri else None
    return GeneratedVideoResponse.model_validate(vid).model_copy(
        update={"signed_video_url": signed}
    )


def render_final_project_video(
    db: Session,
    project_id: UUID,
    current_user: User,
    payload: RenderRequest,
    *,
    ffmpeg_service: FFmpegEditingService | None = None,
    gcs_service: GCSStorageService | None = None,
    settings: Settings | None = None,
    local_clip_overrides: list[Path] | None = None,
    local_narration_overrides: list[Path] | None = None,
    local_bgm_path: Path | None = None,
) -> GeneratedVideoResponse:
    """Assemble project clips, narration, and subtitles into a final MP4 using FFmpeg."""
    cfg = settings or get_settings()
    gcs = gcs_service or GCSStorageService(cfg)
    ffmpeg = ffmpeg_service or FFmpegEditingService()
    project = _authorize_project(db, project_id, current_user)

    if not ffmpeg.is_available():
        raise RenderPreconditionError("FFmpeg is not installed on this execution host.")

    scene_clips = list(
        db.scalars(
            select(GeneratedVideo)
            .where(
                GeneratedVideo.project_id == project.id,
                GeneratedVideo.video_type == GeneratedVideoType.SCENE_CLIP,
            )
            .order_by(GeneratedVideo.created_at.asc())
        ).all()
    )

    if not scene_clips and not local_clip_overrides:
        raise RenderPreconditionError(
            "No generated Veo scene clips exist for this project yet. Generate scene clips first."
        )

    requires_gcs_clips = any(clip.gcs_uri.startswith("gs://") for clip in scene_clips)
    if requires_gcs_clips and not cfg.gcs_configured and not local_clip_overrides:
        raise RenderPreconditionError(
            "GCS_MEDIA_BUCKET must be configured to download gs:// scene clips."
        )

    narrations = list(
        db.scalars(
            select(Narration)
            .where(
                Narration.project_id == project.id,
                Narration.language == payload.language.value,
                Narration.gcs_uri.is_not(None),
            )
            .order_by(Narration.created_at.asc())
        ).all()
    )

    subtitle = db.scalar(
        select(Subtitle)
        .where(
            Subtitle.project_id == project.id,
            Subtitle.language == payload.language.value,
        )
        .order_by(Subtitle.created_at.desc())
    )

    with tempfile.TemporaryDirectory(prefix="mythverse_render_") as tmp:
        work_dir = Path(tmp)

        clip_paths: list[Path] = []
        if local_clip_overrides:
            clip_paths = list(local_clip_overrides)
        else:
            for idx, clip in enumerate(scene_clips):
                dst = work_dir / f"clip_{idx}.mp4"
                gcs.download_to_file(gcs_uri=clip.gcs_uri, destination_path=str(dst))
                clip_paths.append(dst)

        narration_paths: list[Path] = []
        if local_narration_overrides:
            narration_paths = list(local_narration_overrides)
        else:
            for idx, narr in enumerate(narrations):
                if narr.gcs_uri and (cfg.gcs_configured or narr.gcs_uri.startswith("local://")):
                    raw_ext = Path(narr.gcs_uri).suffix.lower()
                    ext = raw_ext if raw_ext in {".wav", ".mp3", ".m4a", ".ogg", ".flac", ".aac"} else ".wav"
                    dst = work_dir / f"narr_{idx}{ext}"
                    gcs.download_to_file(gcs_uri=narr.gcs_uri, destination_path=str(dst))
                    narration_paths.append(dst)

        subtitle_path: Path | None = None
        if payload.include_subtitles and subtitle is not None:
            subtitle_path = work_dir / f"subs_{payload.language.value}.{subtitle.format}"
            if subtitle.content:
                subtitle_path.write_text(subtitle.content, encoding="utf-8")
            elif subtitle.gcs_uri and (cfg.gcs_configured or subtitle.gcs_uri.startswith("local://")):
                gcs.download_to_file(
                    gcs_uri=subtitle.gcs_uri,
                    destination_path=str(subtitle_path),
                )

        render_id = uuid4()
        output_file = work_dir / f"final_{payload.language.value}_{render_id}.mp4"

        meta = ffmpeg.assemble_video(
            clip_paths=clip_paths,
            output_path=output_file,
            video_format=project.video_format,
            narration_paths=narration_paths,
            bgm_path=local_bgm_path,
            bgm_volume=payload.bgm_volume,
            subtitle_path=subtitle_path,
            work_dir=work_dir,
        )

        final_gcs_uri = gcs.upload_or_store_bytes(
            object_path=f"projects/{project.id}/renders/{payload.language.value}/{render_id}.mp4",
            data=meta.output_path.read_bytes(),
            content_type="video/mp4",
        )

    aspect_ratio = "9:16" if project.video_format.value == "youtube_shorts_9_16" else "16:9"
    video_row = GeneratedVideo(
        id=render_id,
        project_id=project.id,
        language=payload.language.value,
        video_type=GeneratedVideoType.FINAL_RENDER,
        aspect_ratio=aspect_ratio,
        duration_seconds=meta.duration_seconds,
        resolution=meta.resolution,
        gcs_uri=final_gcs_uri,
        qa_status=QAStatus.PENDING,
        user_approved=False,
    )
    db.add(video_row)
    db.add(
        UsageRecord(
            user_id=project.owner_id,
            project_id=project.id,
            service_name="cloud_run_ffmpeg",
            operation_type="final_render",
            model_id="ffmpeg-6.1",
            units=Decimal(str(meta.duration_seconds or 1)),
            unit_label="seconds",
            estimated_cost_usd=Decimal("0.0100"),
            metadata_json={
                "language": payload.language.value,
                "resolution": meta.resolution,
                "clips_count": len(clip_paths),
            },
        )
    )
    project.estimated_cost_usd = project.estimated_cost_usd + Decimal("0.0100")
    project.status = ProjectStatus.EDITING
    project.current_step = max(project.current_step, 12)
    db.commit()
    db.refresh(video_row)
    return _video_to_response(video_row, gcs)


def list_project_renders(
    db: Session,
    project_id: UUID,
    current_user: User,
    *,
    gcs_service: GCSStorageService | None = None,
) -> RenderOverviewResponse:
    project = _authorize_project(db, project_id, current_user)
    gcs = gcs_service or GCSStorageService()
    videos = list(
        db.scalars(
            select(GeneratedVideo)
            .where(GeneratedVideo.project_id == project.id)
            .order_by(GeneratedVideo.created_at.desc())
        ).all()
    )
    return RenderOverviewResponse(
        project_id=project.id,
        ffmpeg_available=FFmpegEditingService.is_available(),
        videos=[_video_to_response(v, gcs) for v in videos],
    )
