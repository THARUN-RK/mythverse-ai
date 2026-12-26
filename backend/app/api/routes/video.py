"""Video generation, job polling, retry, and cancellation REST endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.video import VideoGenerateRequest, VideoJobListResponse, VideoJobResponse
from app.services.project_service import ProjectAccessDeniedError, ProjectNotFoundError
from app.services.video_job_service import (
    CloudNotConfiguredError,
    CostLimitExceededError,
    VideoJobConflictError,
    VideoJobNotFoundError,
    cancel_video_job,
    create_and_dispatch_video_job,
    list_project_video_jobs,
    retry_video_job,
    sync_and_get_video_job,
)

router = APIRouter(prefix="/api/video", tags=["Video Generation"])


@router.post("/generate", response_model=VideoJobResponse, status_code=status.HTTP_202_ACCEPTED)
def generate_video_route(
    payload: VideoGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> VideoJobResponse:
    """Create an async Google Veo clip job and dispatch it through Cloud Tasks."""
    try:
        return create_and_dispatch_video_job(db, current_user, payload)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except VideoJobConflictError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except CostLimitExceededError as exc:
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=str(exc)) from exc
    except CloudNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.get("/projects/{project_id}/jobs", response_model=VideoJobListResponse)
def list_project_jobs_route(
    project_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> VideoJobListResponse:
    """List all asynchronous Veo video jobs for an owned project."""
    try:
        return list_project_video_jobs(db, project_id, current_user)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.get("/jobs/{job_id}", response_model=VideoJobResponse)
async def get_video_job_route(
    job_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> VideoJobResponse:
    """Poll job progress (syncing live Vertex AI Veo operation state when active)."""
    try:
        return await sync_and_get_video_job(db, job_id, current_user)
    except VideoJobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.post("/jobs/{job_id}/retry", response_model=VideoJobResponse, status_code=status.HTTP_202_ACCEPTED)
def retry_video_job_route(
    job_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> VideoJobResponse:
    """Retry a failed or cancelled video generation job within max attempt and budget limits."""
    try:
        return retry_video_job(db, job_id, current_user)
    except VideoJobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except VideoJobConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except CostLimitExceededError as exc:
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=str(exc)) from exc
    except CloudNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.post("/jobs/{job_id}/cancel", response_model=VideoJobResponse)
def cancel_video_job_route(
    job_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> VideoJobResponse:
    """Cancel a queued or running video job."""
    try:
        return cancel_video_job(db, job_id, current_user)
    except VideoJobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except VideoJobConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
