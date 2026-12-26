"""Mythology video production Project ORM model."""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import Enum as SAEnum, ForeignKey, Integer, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import JSON_VARIANT, Base, TimestampMixin
from app.models.enums import ProjectStatus, SupportedLanguage, TopicCategory, VideoFormat

if TYPE_CHECKING:
    from app.models.character import Character
    from app.models.media import Narration, Subtitle
    from app.models.publishing import PublishingJob
    from app.models.scene import Scene
    from app.models.story import Story, StorySource
    from app.models.usage import UsageRecord
    from app.models.user import User
    from app.models.video import GeneratedVideo, VideoJob


class Project(TimestampMixin, Base):
    """Top-level workspace project for generating a multilingual mythology video."""

    __tablename__ = "projects"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    topic_category: Mapped[TopicCategory] = mapped_column(
        SAEnum(TopicCategory, native_enum=False, length=64),
        nullable=False,
        index=True,
    )
    topic_query: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    primary_language: Mapped[SupportedLanguage] = mapped_column(
        SAEnum(SupportedLanguage, native_enum=False, length=16),
        default=SupportedLanguage.ENGLISH,
        nullable=False,
    )
    target_languages: Mapped[list[str]] = mapped_column(
        JSON_VARIANT,
        default=lambda: [SupportedLanguage.ENGLISH.value],
        nullable=False,
    )
    video_format: Mapped[VideoFormat] = mapped_column(
        SAEnum(VideoFormat, native_enum=False, length=32),
        default=VideoFormat.YOUTUBE_SHORTS_9_16,
        nullable=False,
    )
    target_duration_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)

    status: Mapped[ProjectStatus] = mapped_column(
        SAEnum(ProjectStatus, native_enum=False, length=32),
        default=ProjectStatus.DRAFT,
        index=True,
        nullable=False,
    )
    current_step: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    cost_limit_usd: Mapped[Decimal] = mapped_column(
        Numeric(10, 4),
        default=Decimal("10.0000"),
        nullable=False,
    )
    estimated_cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(10, 4),
        default=Decimal("0.0000"),
        nullable=False,
    )

    owner: Mapped[User] = relationship(back_populates="projects")
    stories: Mapped[list[Story]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    story_sources: Mapped[list[StorySource]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    scenes: Mapped[list[Scene]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="Scene.scene_number",
    )
    characters: Mapped[list[Character]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    video_jobs: Mapped[list[VideoJob]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    generated_videos: Mapped[list[GeneratedVideo]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    narrations: Mapped[list[Narration]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    subtitles: Mapped[list[Subtitle]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    publishing_jobs: Mapped[list[PublishingJob]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    usage_records: Mapped[list[UsageRecord]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
