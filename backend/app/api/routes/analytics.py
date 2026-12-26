"""Project analytics REST endpoint aggregating database and YouTube telemetry."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.phase5 import ProjectAnalyticsResponse
from app.services.analytics_service import get_project_analytics
from app.services.project_service import ProjectAccessDeniedError, ProjectNotFoundError

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/{project_id}", response_model=ProjectAnalyticsResponse)
async def get_project_analytics_route(
    project_id: UUID,
    sync_youtube: bool = Query(default=False, description="Fetch live view/like stats if YouTube is connected"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProjectAnalyticsResponse:
    """Return real production progress, scriptural source tiers, cost telemetry, and YouTube stats."""
    try:
        return await get_project_analytics(
            db,
            project_id,
            current_user,
            sync_youtube=sync_youtube,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
