"""Asynchronous Google Veo video job and rendered video output ORM models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import JSON_VARIANT, Base, TimestampMixin
from app.models.enums import GeneratedVideoType, QAStatus, VideoJobStatus

if TYPE_CHECKING:
    from app.models.project import Project
    from app.models.publishing import PublishingJob
    from app.models.scene import Scene


class VideoJob(TimestampMixin, Base):
    """Tracks asynchronous Vertex AI Veo generation jobs, retries, and GCS outputs."""

    __tablename__ = "video_jobs"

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
    idempotency_key: Mapped[str] = mapped_column(
        String(128),
        unique=True,
        index=True,
        nullable=False,
    )
    provider: Mapped[str] = mapped_column(String(50), default="vertex_ai_veo", nullable=False)
    model_id: Mapped[str] = mapped_column(
        String(100),
        default="veo-3.1-fast-generate-001",
        nullable=False,
    )
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    veo_operation_id: Mapped[str | None] = mapped_column(
        String(300),
        index=True,
        nullable=True,
    )
    cloud_task_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    generation_status: Mapped[VideoJobStatus] = mapped_column(
        SAEnum(VideoJobStatus, native_enum=False, length=32),
        default=VideoJobStatus.QUEUED,
        index=True,
        nullable=False,
    )
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=600, nullable=False)
    output_gcs_uri: Mapped[str | None] = mapped_column(String(500), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    generation_cost_estimate: Mapped[Decimal] = mapped_column(
        Numeric(10, 4),
        default=Decimal("0.0000"),
        nullable=False,
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    project: Mapped[Project] = relationship(back_populates="video_jobs")
    scene: Mapped[Scene | None] = relationship(back_populates="video_jobs")
    generated_videos: Mapped[list[GeneratedVideo]] = relationship(back_populates="video_job")


class GeneratedVideo(TimestampMixin, Base):
    """Completed video asset (individual scene clip or FFmpeg-assembled final render)."""

    __tablename__ = "generated_videos"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    video_job_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("video_jobs.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    video_type: Mapped[GeneratedVideoType] = mapped_column(
        SAEnum(GeneratedVideoType, native_enum=False, length=32),
        default=GeneratedVideoType.FINAL_RENDER,
        nullable=False,
    )
    aspect_ratio: Mapped[str] = mapped_column(String(16), nullable=False)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    resolution: Mapped[str | None] = mapped_column(String(32), nullable=True)
    gcs_uri: Mapped[str] = mapped_column(String(500), nullable=False)
    qa_status: Mapped[QAStatus] = mapped_column(
        SAEnum(QAStatus, native_enum=False, length=32),
        default=QAStatus.PENDING,
        nullable=False,
    )
    qa_report: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT, nullable=True)
    user_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    project: Mapped[Project] = relationship(back_populates="generated_videos")
    video_job: Mapped[VideoJob | None] = relationship(back_populates="generated_videos")
    publishing_jobs: Mapped[list[PublishingJob]] = relationship(back_populates="generated_video")
