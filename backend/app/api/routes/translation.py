"""Multilingual translation and subtitle REST endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.agents.gemini_gateway import GeminiProviderError
from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.phase4 import (
    SubtitleManualCreateRequest,
    SubtitleResponse,
    TranslationGenerateRequest,
    TranslationGenerateResponse,
    TranslationOverviewResponse,
)
from app.services.gcs_service import GCSStorageError
from app.services.project_service import ProjectAccessDeniedError, ProjectNotFoundError
from app.services.story_service import StoryNotFoundError
from app.services.translation_service import (
    create_manual_subtitle,
    generate_translations,
    list_translations_and_subtitles,
)

router = APIRouter(prefix="/api/translation", tags=["Translation & Subtitles"])


@router.post("/generate", response_model=TranslationGenerateResponse, status_code=status.HTTP_201_CREATED)
async def generate_translation_route(
    payload: TranslationGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TranslationGenerateResponse:
    """Translate screenplay and scene narrations into English, Hindi, and Kannada + SRT tracks."""
    try:
        return await generate_translations(db, current_user, payload)
    except (ProjectNotFoundError, StoryNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except GCSStorageError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except GeminiProviderError as exc:
        code = (
            status.HTTP_503_SERVICE_UNAVAILABLE
            if exc.not_configured
            else status.HTTP_502_BAD_GATEWAY
        )
        raise HTTPException(status_code=code, detail=exc.message) from exc


@router.post("/subtitles", response_model=SubtitleResponse, status_code=status.HTTP_201_CREATED)
def create_manual_subtitle_route(
    payload: SubtitleManualCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SubtitleResponse:
    """Save an authored or edited SRT/VTT subtitle track to PostgreSQL."""
    try:
        return create_manual_subtitle(db, current_user, payload)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except GCSStorageError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.get("/{project_id}", response_model=TranslationOverviewResponse)
def list_translations_route(
    project_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TranslationOverviewResponse:
    """List localized screenplay versions and subtitle tracks for a project."""
    try:
        return list_translations_and_subtitles(db, project_id, current_user)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
