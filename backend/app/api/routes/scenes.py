"""Scene breakdown and Step 7 reference image REST endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.agents.gemini_gateway import GeminiProviderError
from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.story import (
    SceneAndCharacterGenerationResponse,
    SceneGenerateRequest,
    SceneListResponse,
    SceneResponse,
    SceneUpdateRequest,
)
from app.services.gcs_service import GCSStorageError
from app.services.project_service import ProjectAccessDeniedError, ProjectNotFoundError
from app.services.scene_character_service import (
    SceneNotFoundError,
    StoryApprovalRequiredError,
    generate_scene_reference_image,
    generate_scenes_and_characters,
    list_project_scenes,
    update_scene,
)
from app.services.story_service import StoryNotFoundError

router = APIRouter(prefix="/api/scenes", tags=["Scenes"])


@router.post(
    "/generate",
    response_model=SceneAndCharacterGenerationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def generate_scenes_route(
    payload: SceneGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SceneAndCharacterGenerationResponse:
    """Run LangGraph Character -> Scene breakdown on an approved screenplay."""
    try:
        return await generate_scenes_and_characters(db, current_user, payload)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except StoryNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except StoryApprovalRequiredError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except GeminiProviderError as exc:
        code = (
            status.HTTP_503_SERVICE_UNAVAILABLE
            if exc.not_configured
            else status.HTTP_502_BAD_GATEWAY
        )
        raise HTTPException(status_code=code, detail=exc.message) from exc


@router.get("/{project_id}", response_model=SceneListResponse)
def list_project_scenes_route(
    project_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SceneListResponse:
    """Return ordered scenes for a project."""
    try:
        return list_project_scenes(db, project_id, current_user)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.patch("/item/{scene_id}", response_model=SceneResponse)
def update_scene_route(
    scene_id: UUID,
    payload: SceneUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SceneResponse:
    """Edit visual prompt, narration, camera direction, or duration on a scene."""
    try:
        return update_scene(db, scene_id, current_user, payload)
    except SceneNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.post("/item/{scene_id}/reference-image", response_model=SceneResponse, status_code=status.HTTP_201_CREATED)
async def generate_scene_reference_route(
    scene_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SceneResponse:
    """Invoke Step 7 Image Agent to generate and archive a scene reference image in GCS."""
    try:
        return await generate_scene_reference_image(db, scene_id, current_user)
    except SceneNotFoundError as exc:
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
    except GCSStorageError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
