"""Story screenplay and mythology source attribution ORM models."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin
from app.models.enums import SourceClassification, StoryApprovalStatus

if TYPE_CHECKING:
    from app.models.project import Project
    from app.models.scene import Scene


class Story(TimestampMixin, Base):
    """Generated or localized screenplay tied to a project with explicit user approval gate."""

    __tablename__ = "stories"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    logline: Mapped[str | None] = mapped_column(Text, nullable=True)
    screenplay_markdown: Mapped[str] = mapped_column(Text, nullable=False)
    moral_takeaway: Mapped[str | None] = mapped_column(Text, nullable=True)
    accuracy_review_status: Mapped[StoryApprovalStatus] = mapped_column(
        SAEnum(StoryApprovalStatus, native_enum=False, length=32),
        default=StoryApprovalStatus.PENDING_REVIEW,
        nullable=False,
    )
    is_approved_for_video: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    project: Mapped[Project] = relationship(back_populates="stories")
    sources: Mapped[list[StorySource]] = relationship(
        back_populates="story",
        cascade="all, delete-orphan",
    )
    scenes: Mapped[list[Scene]] = relationship(
        back_populates="story",
        cascade="all, delete-orphan",
    )


class StorySource(TimestampMixin, Base):
    """Citation record distinguishing primary scripture from retellings or creative additions."""

    __tablename__ = "story_sources"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    story_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("stories.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    source_title: Mapped[str] = mapped_column(String(300), nullable=False)
    classification: Mapped[SourceClassification] = mapped_column(
        SAEnum(SourceClassification, native_enum=False, length=64),
        nullable=False,
        index=True,
    )
    citation_reference: Mapped[str | None] = mapped_column(String(300), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    excerpt_summary: Mapped[str] = mapped_column(Text, nullable=False)
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    project: Mapped[Project] = relationship(back_populates="story_sources")
    story: Mapped[Story | None] = relationship(back_populates="sources")
