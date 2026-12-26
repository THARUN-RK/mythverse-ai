"""Story screenplay, research source citations, and review approval REST endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.agents.gemini_gateway import GeminiProviderError
from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.story import (
    ProjectStoriesResponse,
    StoryApprovalRequest,
    StoryCreateManualRequest,
    StoryGenerateRequest,
    StoryResponse,
    StorySourceCreate,
    StorySourceResponse,
    StoryUpdateRequest,
)
from app.services.project_service import ProjectAccessDeniedError, ProjectNotFoundError
from app.services.story_service import (
    StoryNotFoundError,
    add_story_source,
    approve_story,
    create_manual_story,
    generate_story_with_agents,
    get_story_detail,
    list_project_stories,
    update_story,
)

router = APIRouter(prefix="/api/stories", tags=["Stories & Research"])


@router.post("/generate", response_model=StoryResponse, status_code=status.HTTP_201_CREATED)
async def generate_story_route(
    payload: StoryGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StoryResponse:
    """Run Research Agent + Story Agent via LangGraph and persist story & classified sources."""
    try:
        return await generate_story_with_agents(db, current_user, payload)
    except ProjectNotFoundError as exc:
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


@router.post("", response_model=StoryResponse, status_code=status.HTTP_201_CREATED)
def create_manual_story_route(
    payload: StoryCreateManualRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StoryResponse:
    """Create or save an authored screenplay and classified mythology sources."""
    try:
        return create_manual_story(db, current_user, payload)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.get("/project/{project_id}", response_model=ProjectStoriesResponse)
def list_project_stories_route(
    project_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProjectStoriesResponse:
    """List all story screenplay drafts and research sources for a project."""
    try:
        return list_project_stories(db, project_id, current_user)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.get("/{story_id}", response_model=StoryResponse)
def get_story_route(
    story_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StoryResponse:
    """Retrieve a single screenplay along with its classified source references."""
    try:
        return get_story_detail(db, story_id, current_user)
    except StoryNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.patch("/{story_id}", response_model=StoryResponse)
def update_story_route(
    story_id: UUID,
    payload: StoryUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StoryResponse:
    """Edit screenplay text or metadata (resets approval status if script text changes)."""
    try:
        return update_story(db, story_id, current_user, payload)
    except StoryNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.post("/{story_id}/approve", response_model=StoryResponse)
def approve_story_route(
    story_id: UUID,
    payload: StoryApprovalRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StoryResponse:
    """Approve or mark a screenplay as needing revision before scene/video generation."""
    try:
        return approve_story(db, story_id, current_user, payload)
    except StoryNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.post("/{story_id}/sources", response_model=StorySourceResponse, status_code=status.HTTP_201_CREATED)
def add_story_source_route(
    story_id: UUID,
    payload: StorySourceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StorySourceResponse:
    """Attach an additional classified source citation to a screenplay."""
    try:
        return add_story_source(db, story_id, current_user, payload)
    except StoryNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
