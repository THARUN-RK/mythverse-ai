"""Multilingual voice narration and subtitle ORM models."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import Float, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.project import Project
    from app.models.scene import Scene


class Narration(TimestampMixin, Base):
    """Localized voice narration track generated for English, Hindi, or Kannada."""

    __tablename__ = "narrations"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    scene_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("scenes.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    language: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    voice_name: Mapped[str] = mapped_column(String(100), nullable=False)
    script_text: Mapped[str] = mapped_column(Text, nullable=False)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    gcs_uri: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="pending", nullable=False)

    project: Mapped[Project] = relationship(back_populates="narrations")
    scene: Mapped[Scene | None] = relationship(back_populates="narrations")


class Subtitle(TimestampMixin, Base):
    """Synchronized subtitle track (.srt / .vtt) for a project language."""

    __tablename__ = "subtitles"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    language: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    format: Mapped[str] = mapped_column(String(16), default="srt", nullable=False)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    gcs_uri: Mapped[str | None] = mapped_column(String(500), nullable=True)

    project: Mapped[Project] = relationship(back_populates="subtitles")
