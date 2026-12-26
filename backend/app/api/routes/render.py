"""FFmpeg video assembly and render inspection REST endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.phase4 import GeneratedVideoResponse, RenderOverviewResponse, RenderRequest
from app.services.ffmpeg_service import FFmpegRenderError
from app.services.gcs_service import GCSStorageError
from app.services.project_service import ProjectAccessDeniedError, ProjectNotFoundError
from app.services.render_service import (
    RenderPreconditionError,
    list_project_renders,
    render_final_project_video,
)

router = APIRouter(prefix="/api/render", tags=["FFmpeg Rendering"])


@router.post("/{project_id}", response_model=GeneratedVideoResponse, status_code=status.HTTP_201_CREATED)
def render_project_route(
    project_id: UUID,
    payload: RenderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> GeneratedVideoResponse:
    """Combine generated clips, voice narration, BGM, and subtitles via FFmpeg."""
    try:
        return render_final_project_video(db, project_id, current_user, payload)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except RenderPreconditionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except GCSStorageError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except FFmpegRenderError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc


@router.get("/{project_id}", response_model=RenderOverviewResponse)
def list_renders_route(
    project_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RenderOverviewResponse:
    """List scene clips and final FFmpeg renders along with host FFmpeg availability."""
    try:
        return list_project_renders(db, project_id, current_user)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
