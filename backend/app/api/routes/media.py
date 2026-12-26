"""Project media retrieval endpoint generating short-lived GCS signed URLs."""

import mimetypes
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.security import verify_local_media_token
from app.database.session import get_db
from app.models.enums import UserRole
from app.models.project import Project
from app.models.scene import Scene
from app.models.user import User
from app.models.video import GeneratedVideo
from app.schemas.video import MediaAssetItem, ProjectMediaResponse
from app.services.gcs_service import GCSStorageService

router = APIRouter(prefix="/api/media", tags=["Media"])


@router.get("/local/{object_path:path}")
def download_signed_local_media(
    object_path: str,
    expires: int = Query(...),
    sig: str = Query(...),
):
    """Serve a local-disk fallback media asset verified by short-lived HMAC signature."""
    settings = get_settings()
    gcs = GCSStorageService(settings)
    try:
        normalized = gcs.normalize_object_path(object_path)
        target = gcs.resolve_local_path(f"local://{normalized}")
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if not verify_local_media_token(
        normalized,
        expires,
        sig,
        secret_key=settings.jwt_secret_key,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or expired local media signature.",
        )

    if not target.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media asset not found.")

    media_type, _ = mimetypes.guess_type(str(target))
    return FileResponse(path=str(target), media_type=media_type or "application/octet-stream")


@router.get("/{project_id}", response_model=ProjectMediaResponse)
def get_project_media_route(
    project_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProjectMediaResponse:
    """Return project video clips, renders, and scene reference images with signed GCS URLs."""
    project = db.scalar(select(Project).where(Project.id == project_id))
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    if project.owner_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this project's media.",
        )

    settings = get_settings()
    gcs = GCSStorageService(settings)
    items: list[MediaAssetItem] = []

    videos = list(
        db.scalars(
            select(GeneratedVideo)
            .where(GeneratedVideo.project_id == project.id)
            .order_by(GeneratedVideo.created_at.desc())
        ).all()
    )
    for vid in videos:
        items.append(
            MediaAssetItem(
                id=vid.id,
                media_kind="video",
                title=f"{vid.video_type.value.replace('_', ' ').title()} ({vid.aspect_ratio})",
                language=vid.language,
                aspect_ratio=vid.aspect_ratio,
                video_type=vid.video_type,
                qa_status=vid.qa_status,
                gcs_uri=vid.gcs_uri,
                signed_url=gcs.generate_signed_url(vid.gcs_uri),
                created_at=vid.created_at,
            )
        )

    scenes = list(
        db.scalars(
            select(Scene)
            .where(Scene.project_id == project.id, Scene.reference_image_gcs_uri.is_not(None))
            .order_by(Scene.scene_number.asc())
        ).all()
    )
    for scene in scenes:
        if scene.reference_image_gcs_uri:
            items.append(
                MediaAssetItem(
                    id=scene.id,
                    media_kind="reference_image",
                    title=f"Scene {scene.scene_number}: {scene.title}",
                    language=project.primary_language.value,
                    gcs_uri=scene.reference_image_gcs_uri,
                    signed_url=gcs.generate_signed_url(scene.reference_image_gcs_uri),
                    created_at=scene.created_at,
                )
            )

    return ProjectMediaResponse(
        project_id=project.id,
        gcs_bucket_configured=settings.gcs_configured,
        items=items,
    )
