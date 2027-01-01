"""Voice narration synthesis REST endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.agents.gemini_gateway import GeminiProviderError
from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.phase4 import NarrationListResponse, NarrationResponse, VoiceGenerateRequest
from app.services.gcs_service import GCSStorageError
from app.services.project_service import ProjectAccessDeniedError, ProjectNotFoundError
from app.services.voice_service import (
    VoiceInputError,
    generate_voice_narration,
    list_project_narrations,
)

router = APIRouter(prefix="/api/voice", tags=["Voice Narration"])


@router.post("/generate", response_model=NarrationResponse, status_code=status.HTTP_201_CREATED)
async def generate_voice_route(
    payload: VoiceGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> NarrationResponse:
    """Generate multilingual voice narration audio using Gemini TTS."""
    try:
        return await generate_voice_narration(db, current_user, payload)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except VoiceInputError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except GeminiProviderError as exc:
        code = (
            status.HTTP_503_SERVICE_UNAVAILABLE
            if exc.not_configured
            else status.HTTP_502_BAD_GATEWAY
        )
        raise HTTPException(status_code=code, detail=exc.message) from exc
    except GCSStorageError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.get("/{project_id}", response_model=NarrationListResponse)
def list_narrations_route(
    project_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> NarrationListResponse:
    """List synthesized narration tracks for a project."""
    try:
        return list_project_narrations(db, project_id, current_user)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
