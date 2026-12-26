"""Character identity and visual reference ORM models."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.project import Project


class Character(TimestampMixin, Base):
    """Consistent character profile and iconography guide across scenes."""

    __tablename__ = "characters"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    role_in_story: Mapped[str | None] = mapped_column(String(150), nullable=True)
    canonical_description: Mapped[str] = mapped_column(Text, nullable=False)
    visual_style_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    attire_and_iconography: Mapped[str | None] = mapped_column(Text, nullable=True)
    voice_profile: Mapped[str | None] = mapped_column(String(120), nullable=True)

    project: Mapped[Project] = relationship(back_populates="characters")
    references: Mapped[list[CharacterReference]] = relationship(
        back_populates="character",
        cascade="all, delete-orphan",
    )


class CharacterReference(TimestampMixin, Base):
    """Stored GCS visual reference asset for a character."""

    __tablename__ = "character_references"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    character_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("characters.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    reference_type: Mapped[str] = mapped_column(String(50), default="portrait", nullable=False)
    prompt_used: Mapped[str | None] = mapped_column(Text, nullable=True)
    gcs_uri: Mapped[str] = mapped_column(String(500), nullable=False)

    character: Mapped[Character] = relationship(back_populates="references")
