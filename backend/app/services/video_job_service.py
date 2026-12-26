"""Video generation orchestration service managing idempotency, cost limits, polling, and retries."""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import SUPPORTED_VEO_MODELS, Settings, get_settings
from app.models.enums import GeneratedVideoType, ProjectStatus, QAStatus, UserRole, VideoJobStatus
from app.models.project import Project
from app.models.scene import Scene
from app.models.usage import UsageRecord
from app.models.user import User
from app.models.video import GeneratedVideo, VideoJob
from app.schemas.video import VideoGenerateRequest, VideoJobListResponse, VideoJobResponse
from app.services.gcs_service import GCSStorageError, GCSStorageService
from app.services.project_service import ProjectAccessDeniedError, ProjectNotFoundError
from app.services.tasks_service import BaseTaskDispatcher, CloudTasksDispatcher, TaskDispatchError
from app.services.veo_service import VeoProviderError, VertexAIVeoProvider
from app.workers.contracts import VideoJobDispatchPayload

logger = logging.getLogger(__name__)


class VideoJobConflictError(Exception):
    """Raised when a job action is invalid for the job's current state."""


class VideoJobNotFoundError(Exception):
    """Raised when a requested video job does not exist."""


class CostLimitExceededError(Exception):
    """Raised when a video generation job would exceed the project's cost guardrail."""


class CloudNotConfiguredError(Exception):
    """Raised when live Google Cloud services (GCS, Cloud Tasks, Vertex AI) are unconfigured."""


def _authorize_project(db: Session, project_id: UUID, current_user: User) -> Project:
    project = db.scalar(select(Project).where(Project.id == project_id))
    if project is None:
        raise ProjectNotFoundError("Project not found.")
    if project.owner_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise ProjectAccessDeniedError("You do not have permission to access this project.")
    return project


def _build_idempotency_key(payload: VideoGenerateRequest) -> str:
    if payload.idempotency_key:
        return payload.idempotency_key.strip()
    raw = "|".join(
        [
            str(payload.project_id),
            str(payload.scene_id or ""),
            payload.model_id or "",
            payload.prompt.strip(),
        ]
    )
    return f"auto-{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:48]}"


def _to_response(job: VideoJob, gcs_service: GCSStorageService) -> VideoJobResponse:
    signed_url = (
        gcs_service.generate_signed_url(job.output_gcs_uri)
        if job.output_gcs_uri
        else None
    )
    base = VideoJobResponse.model_validate(job)
    return base.model_copy(update={"signed_video_url": signed_url})


def create_and_dispatch_video_job(
    db: Session,
    current_user: User,
    payload: VideoGenerateRequest,
    *,
    dispatcher: BaseTaskDispatcher | None = None,
    gcs_service: GCSStorageService | None = None,
    settings: Settings | None = None,
) -> VideoJobResponse:
    """Create a VideoJob in PostgreSQL and dispatch asynchronously via Cloud Tasks."""
    cfg = settings or get_settings()
    gcs = gcs_service or GCSStorageService(cfg)
    task_dispatcher = dispatcher or CloudTasksDispatcher(cfg)

    project = _authorize_project(db, payload.project_id, current_user)

    if payload.scene_id is not None:
        scene = db.scalar(
            select(Scene).where(Scene.id == payload.scene_id, Scene.project_id == project.id)
        )
        if scene is None:
            raise VideoJobConflictError("Scene does not belong to the specified project.")

    model_id = (payload.model_id or cfg.vertex_veo_model_id).strip()
    if model_id not in SUPPORTED_VEO_MODELS:
        raise VideoJobConflictError(
            f"Unsupported Veo model '{model_id}'. Supported: {', '.join(SUPPORTED_VEO_MODELS)}"
        )

    idem_key = _build_idempotency_key(payload)
    existing = db.scalar(select(VideoJob).where(VideoJob.idempotency_key == idem_key))
    if existing is not None:
        if existing.project_id != project.id:
            raise VideoJobConflictError("Idempotency key belongs to another project.")
        if existing.generation_status not in {VideoJobStatus.FAILED, VideoJobStatus.CANCELLED}:
            return _to_response(existing, gcs)

    estimated_clip_cost = Decimal(str(cfg.veo_cost_estimate_per_clip_usd))
    if project.estimated_cost_usd + estimated_clip_cost > project.cost_limit_usd:
        raise CostLimitExceededError(
            f"Estimated job cost (${estimated_clip_cost}) would exceed project cost limit "
            f"(${project.cost_limit_usd}). Current spend: ${project.estimated_cost_usd}."
        )

    # Require live Cloud Storage & Cloud Tasks configuration unless injected (automated tests).
    if dispatcher is None and (not cfg.gcs_configured or not cfg.cloud_tasks_configured):
        raise CloudNotConfiguredError(
            "Live video generation requires upgrading the Google Cloud project and configuring "
            "GCS_MEDIA_BUCKET, CLOUD_TASKS_QUEUE, and CLOUD_RUN_WORKER_URL."
        )

    job = VideoJob(
        project_id=project.id,
        scene_id=payload.scene_id,
        idempotency_key=idem_key,
        provider="vertex_ai_veo",
        model_id=model_id,
        prompt=payload.prompt.strip(),
        generation_status=VideoJobStatus.QUEUED,
        attempt_count=0,
        max_attempts=payload.max_attempts,
        timeout_seconds=payload.timeout_seconds,
        generation_cost_estimate=estimated_clip_cost,
    )
    db.add(job)
    db.flush()

    dispatch_payload = VideoJobDispatchPayload(
        job_id=str(job.id),
        project_id=str(project.id),
        scene_id=str(payload.scene_id) if payload.scene_id else None,
        idempotency_key=idem_key,
        model_id=model_id,
        attempt=1,
        max_attempts=payload.max_attempts,
    )

    try:
        cloud_task_name = task_dispatcher.dispatch_video_job(
            dispatch_payload,
            timeout_seconds=payload.timeout_seconds,
        )
    except TaskDispatchError as exc:
        job.generation_status = VideoJobStatus.FAILED
        job.error_message = str(exc)
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(job)
        raise CloudNotConfiguredError(str(exc)) from exc

    job.cloud_task_name = cloud_task_name
    job.generation_status = VideoJobStatus.DISPATCHED
    project.status = ProjectStatus.GENERATING_VIDEO
    project.current_step = max(project.current_step, 8)
    db.commit()
    db.refresh(job)
    return _to_response(job, gcs)


def list_project_video_jobs(
    db: Session,
    project_id: UUID,
    current_user: User,
    *,
    gcs_service: GCSStorageService | None = None,
) -> VideoJobListResponse:
    """List video generation history for an owned project."""
    project = _authorize_project(db, project_id, current_user)
    gcs = gcs_service or GCSStorageService()
    jobs = list(
        db.scalars(
            select(VideoJob)
            .where(VideoJob.project_id == project.id)
            .order_by(VideoJob.created_at.desc())
        ).all()
    )
    return VideoJobListResponse(
        project_id=project.id,
        jobs=[_to_response(job, gcs) for job in jobs],
    )


async def sync_and_get_video_job(
    db: Session,
    job_id: UUID,
    current_user: User,
    *,
    veo_provider: VertexAIVeoProvider | None = None,
    gcs_service: GCSStorageService | None = None,
) -> VideoJobResponse:
    """Fetch job status and poll Vertex AI Veo if the operation is still running."""
    job = db.scalar(select(VideoJob).where(VideoJob.id == job_id))
    if job is None:
        raise VideoJobNotFoundError("Video job not found.")

    project = _authorize_project(db, job.project_id, current_user)
    gcs = gcs_service or GCSStorageService()

    if job.generation_status in {VideoJobStatus.RUNNING, VideoJobStatus.POLLING} and job.veo_operation_id:
        now = datetime.now(timezone.utc)
        if job.started_at and now > job.started_at + timedelta(seconds=job.timeout_seconds):
            job.generation_status = VideoJobStatus.FAILED
            job.error_message = f"Video generation timed out after {job.timeout_seconds} seconds."
            job.completed_at = now
            db.commit()
            db.refresh(job)
            return _to_response(job, gcs)

        provider = veo_provider or VertexAIVeoProvider()
        try:
            poll_result = await provider.poll_operation(job.veo_operation_id)
        except VeoProviderError as exc:
            logger.warning("Polling error for job %s: %s", job.id, exc.message)
            if not exc.retryable:
                job.generation_status = VideoJobStatus.FAILED
                job.error_message = exc.message
                job.completed_at = now
                db.commit()
                db.refresh(job)
            return _to_response(job, gcs)

        if poll_result["done"]:
            if poll_result["error"]:
                job.generation_status = VideoJobStatus.FAILED
                job.error_message = poll_result["error"]
                job.completed_at = now
                db.commit()
                db.refresh(job)
            else:
                output_uri = poll_result["video_uri"]
                if not output_uri and poll_result["video_bytes"]:
                    try:
                        output_uri = gcs.upload_bytes(
                            object_path=f"projects/{project.id}/veo-clips/{job.id}.mp4",
                            data=poll_result["video_bytes"],
                            content_type=poll_result.get("mime_type") or "video/mp4",
                        )
                    except GCSStorageError as exc:
                        job.generation_status = VideoJobStatus.FAILED
                        job.error_message = str(exc)
                        job.completed_at = now
                        db.commit()
                        db.refresh(job)
                        return _to_response(job, gcs)

                if not output_uri:
                    job.generation_status = VideoJobStatus.FAILED
                    job.error_message = "Veo operation completed without a video URI or payload."
                    job.completed_at = now
                    db.commit()
                    db.refresh(job)
                else:
                    finalize_succeeded_video_job(
                        db=db,
                        job=job,
                        project=project,
                        output_gcs_uri=output_uri,
                    )
                    db.refresh(job)

    return _to_response(job, gcs)


def finalize_succeeded_video_job(
    *,
    db: Session,
    job: VideoJob,
    project: Project,
    output_gcs_uri: str,
) -> None:
    """Persist completed Veo clip, GeneratedVideo record, and UsageRecord ledger entry."""
    now = datetime.now(timezone.utc)
    job.output_gcs_uri = output_gcs_uri
    job.generation_status = VideoJobStatus.SUCCEEDED
    job.completed_at = now

    aspect_ratio = "9:16" if project.video_format.value == "youtube_shorts_9_16" else "16:9"
    existing_video = db.scalar(
        select(GeneratedVideo).where(GeneratedVideo.video_job_id == job.id)
    )
    if existing_video is None:
        db.add(
            GeneratedVideo(
                project_id=project.id,
                video_job_id=job.id,
                language=project.primary_language.value,
                video_type=GeneratedVideoType.SCENE_CLIP,
                aspect_ratio=aspect_ratio,
                gcs_uri=output_gcs_uri,
                qa_status=QAStatus.PENDING,
            )
        )
        db.add(
            UsageRecord(
                user_id=project.owner_id,
                project_id=project.id,
                service_name="vertex_veo",
                operation_type="generate_clip",
                model_id=job.model_id,
                units=Decimal("1.0000"),
                unit_label="clip",
                estimated_cost_usd=job.generation_cost_estimate,
                metadata_json={"job_id": str(job.id), "veo_operation_id": job.veo_operation_id},
            )
        )
        project.estimated_cost_usd = project.estimated_cost_usd + job.generation_cost_estimate
        project.current_step = max(project.current_step, 10)

    db.commit()


def retry_video_job(
    db: Session,
    job_id: UUID,
    current_user: User,
    *,
    dispatcher: BaseTaskDispatcher | None = None,
    gcs_service: GCSStorageService | None = None,
    settings: Settings | None = None,
) -> VideoJobResponse:
    """Retry a failed or cancelled VideoJob within max_attempts and cost limits."""
    cfg = settings or get_settings()
    gcs = gcs_service or GCSStorageService(cfg)
    task_dispatcher = dispatcher or CloudTasksDispatcher(cfg)

    job = db.scalar(select(VideoJob).where(VideoJob.id == job_id))
    if job is None:
        raise VideoJobNotFoundError("Video job not found.")

    project = _authorize_project(db, job.project_id, current_user)

    if job.generation_status not in {VideoJobStatus.FAILED, VideoJobStatus.CANCELLED}:
        raise VideoJobConflictError(
            f"Only failed or cancelled jobs can be retried (current: {job.generation_status.value})."
        )
    if job.attempt_count >= job.max_attempts:
        raise VideoJobConflictError(
            f"Maximum generation attempts ({job.max_attempts}) reached for this job."
        )
    if project.estimated_cost_usd + job.generation_cost_estimate > project.cost_limit_usd:
        raise CostLimitExceededError("Retrying this job would exceed the project cost limit.")

    if dispatcher is None and (not cfg.gcs_configured or not cfg.cloud_tasks_configured):
        raise CloudNotConfiguredError(
            "Cloud Storage and Cloud Tasks must be configured before retrying live Veo jobs."
        )

    next_attempt = job.attempt_count + 1
    job.generation_status = VideoJobStatus.QUEUED
    job.error_message = None
    job.veo_operation_id = None
    job.completed_at = None

    dispatch_payload = VideoJobDispatchPayload(
        job_id=str(job.id),
        project_id=str(project.id),
        scene_id=str(job.scene_id) if job.scene_id else None,
        idempotency_key=job.idempotency_key,
        model_id=job.model_id,
        attempt=next_attempt,
        max_attempts=job.max_attempts,
    )

    try:
        job.cloud_task_name = task_dispatcher.dispatch_video_job(
            dispatch_payload,
            timeout_seconds=job.timeout_seconds,
        )
    except TaskDispatchError as exc:
        job.generation_status = VideoJobStatus.FAILED
        job.error_message = str(exc)
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        raise CloudNotConfiguredError(str(exc)) from exc

    job.generation_status = VideoJobStatus.DISPATCHED
    db.commit()
    db.refresh(job)
    return _to_response(job, gcs)


def cancel_video_job(
    db: Session,
    job_id: UUID,
    current_user: User,
    *,
    gcs_service: GCSStorageService | None = None,
) -> VideoJobResponse:
    """Cancel an in-flight or queued VideoJob."""
    gcs = gcs_service or GCSStorageService()
    job = db.scalar(select(VideoJob).where(VideoJob.id == job_id))
    if job is None:
        raise VideoJobNotFoundError("Video job not found.")

    _authorize_project(db, job.project_id, current_user)

    if job.generation_status in {
        VideoJobStatus.SUCCEEDED,
        VideoJobStatus.FAILED,
        VideoJobStatus.CANCELLED,
    }:
        raise VideoJobConflictError(
            f"Cannot cancel job in terminal state '{job.generation_status.value}'."
        )

    job.generation_status = VideoJobStatus.CANCELLED
    job.error_message = "Cancelled by user."
    job.completed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(job)
    return _to_response(job, gcs)
