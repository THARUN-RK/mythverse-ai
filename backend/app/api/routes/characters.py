"""Character library and visual reference REST endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.agents.gemini_gateway import GeminiProviderError
from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.story import (
    CharacterCreateRequest,
    CharacterListResponse,
    CharacterResponse,
)
from app.services.gcs_service import GCSStorageError
from app.services.project_service import ProjectAccessDeniedError, ProjectNotFoundError
from app.services.scene_character_service import (
    CharacterNotFoundError,
    create_character,
    generate_character_reference_image,
    list_project_characters,
)

router = APIRouter(prefix="/api/characters", tags=["Characters"])


@router.get("/{project_id}", response_model=CharacterListResponse)
def list_characters_route(
    project_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CharacterListResponse:
    """List canonical character profiles and reference images for a project."""
    try:
        return list_project_characters(db, project_id, current_user)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.post("", response_model=CharacterResponse, status_code=status.HTTP_201_CREATED)
def create_character_route(
    payload: CharacterCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CharacterResponse:
    """Create a character visual bible entry for a project."""
    try:
        return create_character(db, current_user, payload)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.post(
    "/item/{character_id}/reference-image",
    response_model=CharacterResponse,
    status_code=status.HTTP_201_CREATED,
)
async def generate_character_reference_route(
    character_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CharacterResponse:
    """Generate a character reference portrait and upload to private GCS."""
    try:
        return await generate_character_reference_image(db, character_id, current_user)
    except CharacterNotFoundError as exc:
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
