"""Scene breakdown ORM model for individual Veo clip prompts and references."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.media import Narration
    from app.models.project import Project
    from app.models.story import Story
    from app.models.video import VideoJob


class Scene(TimestampMixin, Base):
    """Individual cinematic scene unit feeding reference image, Veo clip, and narration."""

    __tablename__ = "scenes"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    story_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("stories.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    scene_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    setting_description: Mapped[str] = mapped_column(Text, nullable=False)
    narration_text: Mapped[str] = mapped_column(Text, nullable=False)
    visual_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    camera_direction: Mapped[str | None] = mapped_column(String(200), nullable=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=8, nullable=False)
    reference_image_gcs_uri: Mapped[str | None] = mapped_column(String(500), nullable=True)

    project: Mapped[Project] = relationship(back_populates="scenes")
    story: Mapped[Story | None] = relationship(back_populates="scenes")
    video_jobs: Mapped[list[VideoJob]] = relationship(back_populates="scene")
    narrations: Mapped[list[Narration]] = relationship(back_populates="scene")
