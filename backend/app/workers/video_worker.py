"""Cloud Run background worker execution logic for Vertex AI Veo jobs."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.enums import VideoJobStatus
from app.models.project import Project
from app.models.scene import Scene
from app.models.video import VideoJob
from app.services.gcs_service import GCSStorageError, GCSStorageService
from app.services.veo_service import VeoProviderError, VertexAIVeoProvider
from app.workers.contracts import VideoJobDispatchPayload

logger = logging.getLogger(__name__)


class WorkerTransientError(Exception):
    """Raised when Cloud Tasks should retry delivery using queue backoff."""


async def execute_video_job_task(
    db: Session,
    payload: VideoJobDispatchPayload,
    *,
    veo_provider: VertexAIVeoProvider | None = None,
    gcs_service: GCSStorageService | None = None,
    settings: Settings | None = None,
) -> dict[str, str]:
    """Execute one Cloud Tasks invocation: submit prompt to Vertex AI Veo and record operation ID."""
    cfg = settings or get_settings()
    provider = veo_provider or VertexAIVeoProvider(cfg)
    gcs = gcs_service or GCSStorageService(cfg)

    job = db.scalar(select(VideoJob).where(VideoJob.id == UUID(payload.job_id)))
    if job is None:
        logger.error("Worker received unknown job_id=%s", payload.job_id)
        return {"status": "not_found"}

    if job.generation_status in {VideoJobStatus.SUCCEEDED, VideoJobStatus.CANCELLED}:
        return {"status": job.generation_status.value}

    if job.attempt_count >= job.max_attempts:
        job.generation_status = VideoJobStatus.FAILED
        job.error_message = f"Exceeded maximum attempts ({job.max_attempts})."
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        return {"status": "max_attempts_exceeded"}

    project = db.scalar(select(Project).where(Project.id == job.project_id))
    if project is None:
        job.generation_status = VideoJobStatus.FAILED
        job.error_message = "Associated project no longer exists."
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        return {"status": "project_missing"}

    reference_image_uri: str | None = None
    if job.scene_id:
        scene = db.scalar(select(Scene).where(Scene.id == job.scene_id))
        if scene and scene.reference_image_gcs_uri:
            if scene.reference_image_gcs_uri.startswith("gs://"):
                reference_image_uri = scene.reference_image_gcs_uri
            else:
                logger.warning(
                    "Skipping non-GCS scene reference image URI for Veo job %s: %s",
                    job.id,
                    scene.reference_image_gcs_uri,
                )

    job.attempt_count += 1
    job.started_at = datetime.now(timezone.utc)
    job.generation_status = VideoJobStatus.RUNNING
    job.error_message = None
    db.commit()

    try:
        output_prefix = gcs.build_clip_prefix_uri(str(project.id), str(job.id))
        operation_id = await provider.submit_clip_job(
            prompt=job.prompt,
            model_id=job.model_id,
            aspect_ratio=project.video_format.value,
            duration_seconds=6,
            reference_image_uri=reference_image_uri,
            output_gcs_uri=output_prefix,
        )
    except GCSStorageError as exc:
        job.generation_status = VideoJobStatus.FAILED
        job.error_message = str(exc)
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        return {"status": "failed"}
    except VeoProviderError as exc:
        job.error_message = exc.message
        if exc.retryable and job.attempt_count < job.max_attempts:
            job.generation_status = VideoJobStatus.QUEUED
            db.commit()
            raise WorkerTransientError(exc.message) from exc
        job.generation_status = VideoJobStatus.FAILED
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        return {"status": "failed"}

    job.veo_operation_id = operation_id
    job.generation_status = VideoJobStatus.POLLING
    project.current_step = max(project.current_step, 9)
    db.commit()
    return {"status": "polling", "operation_id": operation_id}
