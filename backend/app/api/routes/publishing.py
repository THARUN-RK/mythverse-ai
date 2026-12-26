"""Quality Agent, User Approval Gate, YouTube OAuth, and Video Publishing endpoints."""

from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.gemini_gateway import GeminiProviderError
from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.security import TokenValidationError
from app.database.session import get_db
from app.models.publishing import YouTubeConnection
from app.models.user import User
from app.schemas.phase4 import GeneratedVideoResponse
from app.schemas.phase5 import (
    PublishingJobResponse,
    PublishingOverviewResponse,
    QAReportResponse,
    QARunRequest,
    VideoApprovalRequest,
    YouTubeConnectionStatusResponse,
    YouTubeConnectRequest,
    YouTubeConnectResponse,
    YouTubeUploadRequest,
)
from app.services.gcs_service import GCSStorageError
from app.services.project_service import ProjectAccessDeniedError, ProjectNotFoundError
from app.services.publishing_service import (
    PublishingPreconditionError,
    build_connection_status,
    connect_youtube_account,
    disconnect_youtube_account,
    handle_youtube_oauth_callback,
    list_project_publishing_jobs,
    upload_project_video_to_youtube,
)
from app.services.qa_service import (
    VideoApprovalError,
    VideoNotFoundError,
    run_quality_check,
)
from app.services.qa_service import (
    review_video_approval as apply_video_approval,
)
from app.services.youtube_service import YouTubeAPIError

router = APIRouter(prefix="/api/publishing", tags=["QA & YouTube Publishing"])


@router.get("/youtube/status", response_model=YouTubeConnectionStatusResponse)
def get_youtube_status_route(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> YouTubeConnectionStatusResponse:
    """Return whether a YouTube channel is linked via OAuth2 for this account."""
    cfg = get_settings()
    conn = db.scalar(select(YouTubeConnection).where(YouTubeConnection.user_id == current_user.id))
    return build_connection_status(conn, cfg)


@router.post("/youtube/connect", response_model=YouTubeConnectResponse)
async def connect_youtube_route(
    payload: YouTubeConnectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> YouTubeConnectResponse:
    """Start Google OAuth2 authorization or exchange an authorization code for encrypted tokens."""
    try:
        return await connect_youtube_account(db, current_user, payload)
    except TokenValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except YouTubeAPIError as exc:
        code = (
            status.HTTP_503_SERVICE_UNAVAILABLE
            if exc.not_configured
            else status.HTTP_502_BAD_GATEWAY
        )
        raise HTTPException(status_code=code, detail=exc.message) from exc


@router.get("/youtube/callback")
async def youtube_oauth_callback_route(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    """Handle Google OAuth2 callback redirect and send user back to Publishing Studio."""
    cfg = get_settings()
    target = f"{cfg.frontend_origin.rstrip('/')}/studio/publishing"
    if error:
        return RedirectResponse(url=f"{target}?{urlencode({'youtube_error': error})}")
    if not code or not state:
        return RedirectResponse(url=f"{target}?{urlencode({'youtube_error': 'missing_code_or_state'})}")

    try:
        status_res = await handle_youtube_oauth_callback(db, code=code, state=state)
        return RedirectResponse(
            url=f"{target}?{urlencode({'youtube_connected': 'true', 'channel': status_res.channel_title or ''})}"
        )
    except (TokenValidationError, YouTubeAPIError) as exc:
        return RedirectResponse(url=f"{target}?{urlencode({'youtube_error': str(exc)})}")


@router.delete("/youtube/connect", response_model=YouTubeConnectionStatusResponse)
def disconnect_youtube_route(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> YouTubeConnectionStatusResponse:
    """Remove stored encrypted YouTube OAuth tokens for the current user."""
    return disconnect_youtube_account(db, current_user)


@router.post("/youtube/upload", response_model=PublishingJobResponse, status_code=status.HTTP_201_CREATED)
async def upload_youtube_video_route(
    payload: YouTubeUploadRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PublishingJobResponse:
    """Upload a QA-reviewed and user-approved rendered video to YouTube."""
    try:
        return await upload_project_video_to_youtube(db, current_user, payload)
    except (ProjectNotFoundError, VideoNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except PublishingPreconditionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except GCSStorageError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except YouTubeAPIError as exc:
        code = (
            status.HTTP_503_SERVICE_UNAVAILABLE
            if exc.not_configured
            else status.HTTP_502_BAD_GATEWAY
        )
        raise HTTPException(status_code=code, detail=exc.message) from exc


@router.post("/{project_id}/videos/{video_id}/qa", response_model=QAReportResponse)
async def run_video_qa_route(
    project_id: UUID,
    video_id: UUID,
    payload: QARunRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QAReportResponse:
    """Run automated Quality Agent checks on a rendered or generated project video."""
    try:
        return await run_quality_check(db, project_id, video_id, current_user, payload)
    except (ProjectNotFoundError, VideoNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except GeminiProviderError as exc:
        code = (
            status.HTTP_503_SERVICE_UNAVAILABLE
            if exc.not_configured
            else status.HTTP_502_BAD_GATEWAY
        )
        raise HTTPException(status_code=code, detail=exc.message) from exc


@router.post("/{project_id}/videos/{video_id}/approve", response_model=GeneratedVideoResponse)
def approve_video_route(
    project_id: UUID,
    video_id: UUID,
    payload: VideoApprovalRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> GeneratedVideoResponse:
    """Step 14 approval gate: approve or return a rendered video before YouTube upload."""
    try:
        return apply_video_approval(db, project_id, video_id, current_user, payload)
    except (ProjectNotFoundError, VideoNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except VideoApprovalError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/{project_id}", response_model=PublishingOverviewResponse)
def list_publishing_jobs_route(
    project_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PublishingOverviewResponse:
    """List YouTube connection state and publishing job history for a project."""
    try:
        return list_project_publishing_jobs(db, project_id, current_user)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
