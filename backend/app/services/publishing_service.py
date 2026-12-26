"""YouTube OAuth persistence and approved video publishing service (Workflow Step 15)."""

from __future__ import annotations

import tempfile
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.base import BaseYouTubePublisher
from app.core.config import Settings, get_settings
from app.core.security import (
    TokenValidationError,
    create_oauth_state_token,
    decode_oauth_state_token,
    decrypt_secret,
    encrypt_secret,
)
from app.models.enums import ProjectStatus, PublishingStatus, UserRole
from app.models.project import Project
from app.models.publishing import PublishingJob, YouTubeConnection
from app.models.usage import UsageRecord
from app.models.user import User
from app.models.video import GeneratedVideo
from app.schemas.phase5 import (
    PublishingJobResponse,
    PublishingOverviewResponse,
    YouTubeConnectionStatusResponse,
    YouTubeConnectRequest,
    YouTubeConnectResponse,
    YouTubeUploadRequest,
)
from app.services.gcs_service import GCSStorageService
from app.services.project_service import ProjectAccessDeniedError, ProjectNotFoundError
from app.services.qa_service import VideoNotFoundError
from app.services.youtube_service import (
    GoogleYouTubePublisher,
    YouTubeAPIError,
    build_youtube_authorization_url,
)


class PublishingPreconditionError(Exception):
    """Raised when an unapproved video or disconnected YouTube channel blocks publishing."""


def _authorize_project(db: Session, project_id: UUID, current_user: User) -> Project:
    project = db.scalar(select(Project).where(Project.id == project_id))
    if project is None:
        raise ProjectNotFoundError("Project not found.")
    if project.owner_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise ProjectAccessDeniedError("You do not have permission to access this project.")
    return project


def build_connection_status(
    conn: YouTubeConnection | None,
    settings: Settings,
) -> YouTubeConnectionStatusResponse:
    if conn is None or not conn.is_active:
        return YouTubeConnectionStatusResponse(
            youtube_oauth_configured=settings.youtube_configured,
            connected=False,
        )
    return YouTubeConnectionStatusResponse(
        youtube_oauth_configured=settings.youtube_configured,
        connected=True,
        channel_id=conn.channel_id,
        channel_title=conn.channel_title,
        channel_handle=conn.channel_handle,
        scopes=[s for s in conn.scopes.split() if s],
        connected_at=conn.updated_at,
    )


async def _upsert_youtube_connection(
    db: Session,
    *,
    user_id: UUID,
    code: str,
    redirect_uri: str,
    publisher: BaseYouTubePublisher,
) -> YouTubeConnection:
    tokens = await publisher.exchange_code(code=code, redirect_uri=redirect_uri)
    channel = await publisher.fetch_channel_info(access_token=tokens.access_token)

    expires_at = (
        datetime.now(timezone.utc) + timedelta(seconds=tokens.expires_in)
        if tokens.expires_in
        else None
    )
    existing = db.scalar(select(YouTubeConnection).where(YouTubeConnection.user_id == user_id))
    if existing:
        existing.channel_id = channel.channel_id
        existing.channel_title = channel.channel_title
        existing.channel_handle = channel.channel_handle
        existing.scopes = tokens.scope or existing.scopes
        existing.encrypted_access_token = encrypt_secret(tokens.access_token)
        if tokens.refresh_token:
            existing.encrypted_refresh_token = encrypt_secret(tokens.refresh_token)
        existing.token_expires_at = expires_at
        existing.is_active = True
        conn = existing
    else:
        conn = YouTubeConnection(
            user_id=user_id,
            channel_id=channel.channel_id,
            channel_title=channel.channel_title,
            channel_handle=channel.channel_handle,
            scopes=tokens.scope,
            encrypted_access_token=encrypt_secret(tokens.access_token),
            encrypted_refresh_token=(
                encrypt_secret(tokens.refresh_token) if tokens.refresh_token else None
            ),
            token_expires_at=expires_at,
            is_active=True,
        )
        db.add(conn)

    db.commit()
    db.refresh(conn)
    return conn


async def connect_youtube_account(
    db: Session,
    current_user: User,
    payload: YouTubeConnectRequest,
    *,
    publisher: BaseYouTubePublisher | None = None,
    settings: Settings | None = None,
) -> YouTubeConnectResponse:
    """Initiate Google OAuth2 consent flow or complete authorization_code exchange."""
    cfg = settings or get_settings()
    yt = publisher or GoogleYouTubePublisher(cfg)
    redirect_uri = payload.redirect_uri or cfg.youtube_redirect_uri

    if not payload.authorization_code:
        state_token = create_oauth_state_token(str(current_user.id))
        auth_url = build_youtube_authorization_url(
            cfg,
            state_token=state_token,
            redirect_uri=redirect_uri,
        )
        conn = db.scalar(
            select(YouTubeConnection).where(YouTubeConnection.user_id == current_user.id)
        )
        return YouTubeConnectResponse(
            action="authorize_redirect",
            authorization_url=auth_url,
            state_token=state_token,
            connection=build_connection_status(conn, cfg),
        )

    if payload.state_token:
        state_user_id = decode_oauth_state_token(payload.state_token)
        if state_user_id != str(current_user.id):
            raise TokenValidationError("YouTube OAuth state does not match authenticated user.")

    conn = await _upsert_youtube_connection(
        db,
        user_id=current_user.id,
        code=payload.authorization_code,
        redirect_uri=redirect_uri,
        publisher=yt,
    )
    return YouTubeConnectResponse(
        action="connected",
        connection=build_connection_status(conn, cfg),
    )


async def handle_youtube_oauth_callback(
    db: Session,
    *,
    code: str,
    state: str,
    publisher: BaseYouTubePublisher | None = None,
    settings: Settings | None = None,
) -> YouTubeConnectionStatusResponse:
    """Handle Google OAuth2 callback redirect by validating state JWT and persisting encrypted tokens."""
    cfg = settings or get_settings()
    yt = publisher or GoogleYouTubePublisher(cfg)
    user_id = UUID(decode_oauth_state_token(state))
    conn = await _upsert_youtube_connection(
        db,
        user_id=user_id,
        code=code,
        redirect_uri=cfg.youtube_redirect_uri,
        publisher=yt,
    )
    return build_connection_status(conn, cfg)


def disconnect_youtube_account(db: Session, current_user: User, settings: Settings | None = None) -> YouTubeConnectionStatusResponse:
    cfg = settings or get_settings()
    conn = db.scalar(select(YouTubeConnection).where(YouTubeConnection.user_id == current_user.id))
    if conn is not None:
        db.delete(conn)
        db.commit()
    return build_connection_status(None, cfg)


async def ensure_fresh_access_token(
    db: Session,
    conn: YouTubeConnection,
    publisher: BaseYouTubePublisher,
) -> str:
    """Decrypt stored access token, refreshing automatically when near expiry."""
    now = datetime.now(timezone.utc)
    if (
        conn.token_expires_at is not None
        and conn.token_expires_at <= now + timedelta(minutes=2)
        and conn.encrypted_refresh_token
    ):
        refresh_token = decrypt_secret(conn.encrypted_refresh_token)
        refreshed = await publisher.refresh_access_token(refresh_token=refresh_token)
        conn.encrypted_access_token = encrypt_secret(refreshed.access_token)
        if refreshed.expires_in:
            conn.token_expires_at = now + timedelta(seconds=refreshed.expires_in)
        db.commit()
        return refreshed.access_token
    return decrypt_secret(conn.encrypted_access_token)


async def upload_project_video_to_youtube(
    db: Session,
    current_user: User,
    payload: YouTubeUploadRequest,
    *,
    publisher: BaseYouTubePublisher | None = None,
    gcs_service: GCSStorageService | None = None,
    settings: Settings | None = None,
    local_video_override: Path | None = None,
) -> PublishingJobResponse:
    """Publish a user-approved rendered video to the user's connected YouTube channel."""
    cfg = settings or get_settings()
    yt = publisher or GoogleYouTubePublisher(cfg)
    gcs = gcs_service or GCSStorageService(cfg)

    project = _authorize_project(db, payload.project_id, current_user)
    video = db.scalar(
        select(GeneratedVideo).where(
            GeneratedVideo.id == payload.video_id,
            GeneratedVideo.project_id == project.id,
        )
    )
    if video is None:
        raise VideoNotFoundError("Generated video not found for this project.")

    if not video.user_approved:
        raise PublishingPreconditionError(
            "Video must pass Quality Agent checks and receive manual user approval before YouTube upload."
        )

    conn = db.scalar(
        select(YouTubeConnection).where(
            YouTubeConnection.user_id == project.owner_id,
            YouTubeConnection.is_active.is_(True),
        )
    )
    if conn is None:
        raise PublishingPreconditionError(
            "Connect a YouTube channel via OAuth2 before uploading."
        )

    if not local_video_override:
        if not video.gcs_uri:
            raise PublishingPreconditionError("Rendered video has no stored asset URI.")
        if video.gcs_uri.startswith("gs://") and not cfg.gcs_configured:
            raise PublishingPreconditionError(
                "GCS_MEDIA_BUCKET must be configured to retrieve gs:// rendered video files for upload."
            )

    job = PublishingJob(
        project_id=project.id,
        generated_video_id=video.id,
        platform="youtube",
        language=video.language,
        title=payload.title,
        description=payload.description,
        tags=payload.tags,
        privacy_status=payload.privacy_status,
        status=PublishingStatus.UPLOADING,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    try:
        access_token = await ensure_fresh_access_token(db, conn, yt)
        with tempfile.TemporaryDirectory(prefix="mythverse_yt_") as tmp_dir_str:
            if local_video_override is not None:
                local_path = local_video_override
            else:
                local_path = Path(tmp_dir_str) / f"publish_{video.id}.mp4"
                gcs.download_to_file(gcs_uri=video.gcs_uri, destination_path=str(local_path))

            uploaded = await yt.upload_video(
                access_token=access_token,
                video_file_path=str(local_path),
                title=payload.title,
                description=payload.description,
                tags=payload.tags,
                privacy_status=payload.privacy_status,
                category_id=payload.category_id,
            )

        now = datetime.now(timezone.utc)
        job.status = PublishingStatus.PUBLISHED
        job.external_video_id = uploaded.external_video_id
        job.external_url = uploaded.external_url
        job.privacy_status = uploaded.privacy_status
        job.published_at = now
        job.error_message = None

        db.add(
            UsageRecord(
                user_id=project.owner_id,
                project_id=project.id,
                service_name="youtube_data_api",
                operation_type="video_upload",
                model_id="youtube-v3",
                units=Decimal("1.0000"),
                unit_label="upload",
                estimated_cost_usd=Decimal("0.0000"),
                metadata_json={
                    "channel_id": conn.channel_id,
                    "youtube_video_id": uploaded.external_video_id,
                    "privacy_status": uploaded.privacy_status,
                },
            )
        )
        project.status = ProjectStatus.PUBLISHED
        project.current_step = max(project.current_step, 15)
        db.commit()
        db.refresh(job)
        return PublishingJobResponse.model_validate(job)
    except Exception as exc:
        job.status = PublishingStatus.FAILED
        job.error_message = str(exc)[:1000]
        db.commit()
        if isinstance(exc, YouTubeAPIError):
            raise
        raise YouTubeAPIError(f"YouTube upload failed: {exc}") from exc


def list_project_publishing_jobs(
    db: Session,
    project_id: UUID,
    current_user: User,
    *,
    settings: Settings | None = None,
) -> PublishingOverviewResponse:
    cfg = settings or get_settings()
    project = _authorize_project(db, project_id, current_user)
    conn = db.scalar(
        select(YouTubeConnection).where(YouTubeConnection.user_id == project.owner_id)
    )
    jobs = list(
        db.scalars(
            select(PublishingJob)
            .where(PublishingJob.project_id == project.id)
            .order_by(PublishingJob.created_at.desc())
        ).all()
    )
    return PublishingOverviewResponse(
        project_id=project.id,
        youtube_connection=build_connection_status(conn, cfg),
        jobs=[PublishingJobResponse.model_validate(j) for j in jobs],
    )
