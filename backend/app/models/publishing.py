"""External platform publishing job ORM model."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import JSON_VARIANT, Base, TimestampMixin
from app.models.enums import PublishingStatus

if TYPE_CHECKING:
    from app.models.project import Project
    from app.models.user import User
    from app.models.video import GeneratedVideo


class PublishingJob(TimestampMixin, Base):
    """Tracks approved video uploads to YouTube (Shorts or Long format)."""

    __tablename__ = "publishing_jobs"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    generated_video_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("generated_videos.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    platform: Mapped[str] = mapped_column(String(32), default="youtube", nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    tags: Mapped[list[str] | None] = mapped_column(JSON_VARIANT, nullable=True)
    privacy_status: Mapped[str] = mapped_column(String(32), default="private", nullable=False)
    status: Mapped[PublishingStatus] = mapped_column(
        SAEnum(PublishingStatus, native_enum=False, length=32),
        default=PublishingStatus.QUEUED,
        nullable=False,
    )
    external_video_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    external_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    analytics_views: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    analytics_likes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    analytics_comments: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    analytics_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    project: Mapped[Project] = relationship(back_populates="publishing_jobs")
    generated_video: Mapped[GeneratedVideo | None] = relationship(
        back_populates="publishing_jobs"
    )


class YouTubeConnection(TimestampMixin, Base):
    """Stores encrypted YouTube OAuth2 channel credentials per user on the server."""

    __tablename__ = "youtube_connections"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    channel_id: Mapped[str] = mapped_column(String(120), nullable=False)
    channel_title: Mapped[str] = mapped_column(String(250), nullable=False)
    channel_handle: Mapped[str | None] = mapped_column(String(120), nullable=True)
    scopes: Mapped[str] = mapped_column(Text, nullable=False)
    encrypted_access_token: Mapped[str] = mapped_column(Text, nullable=False)
    encrypted_refresh_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    user: Mapped[User] = relationship(back_populates="youtube_connection")
