"""Protected Cloud Tasks worker HTTP endpoints."""

import hmac

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.workers.contracts import VideoJobDispatchPayload
from app.workers.video_worker import WorkerTransientError, execute_video_job_task

router = APIRouter(prefix="/api/workers", tags=["Workers"])


def verify_worker_secret(
    x_mythverse_worker_secret: str | None = Header(default=None),
) -> None:
    """Validate internal worker shared secret before running Cloud Tasks payloads."""
    settings = get_settings()
    if not settings.worker_shared_secret or not x_mythverse_worker_secret:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing worker authentication header.",
        )
    if not hmac.compare_digest(x_mythverse_worker_secret, settings.worker_shared_secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid worker authentication secret.",
        )


@router.post("/video-jobs/execute", dependencies=[Depends(verify_worker_secret)])
async def execute_video_job_worker_route(
    payload: VideoJobDispatchPayload,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Receive Cloud Tasks dispatch and submit clip generation to Vertex AI Veo."""
    try:
        return await execute_video_job_task(db, payload)
    except WorkerTransientError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
