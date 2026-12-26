"""Mythology project creation, update, and dashboard summary schemas."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import ProjectStatus, SupportedLanguage, TopicCategory, VideoFormat


class ProjectCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    topic_category: TopicCategory
    topic_query: str = Field(min_length=5, max_length=2000)
    description: str | None = Field(default=None, max_length=4000)
    primary_language: SupportedLanguage = SupportedLanguage.ENGLISH
    target_languages: list[SupportedLanguage] = Field(
        default_factory=lambda: [SupportedLanguage.ENGLISH],
        min_length=1,
        max_length=3,
    )
    video_format: VideoFormat = VideoFormat.YOUTUBE_SHORTS_9_16
    target_duration_seconds: int = Field(default=60, ge=15, le=1800)
    cost_limit_usd: Decimal = Field(default=Decimal("10.00"), gt=Decimal("0"), le=Decimal("500.00"))

    @model_validator(mode="after")
    def ensure_primary_language_included(self) -> "ProjectCreate":
        if self.primary_language not in self.target_languages:
            self.target_languages = [self.primary_language, *self.target_languages]
        # Deduplicate while preserving order
        seen: set[SupportedLanguage] = set()
        deduped: list[SupportedLanguage] = []
        for lang in self.target_languages:
            if lang not in seen:
                seen.add(lang)
                deduped.append(lang)
        self.target_languages = deduped
        return self


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    topic_query: str | None = Field(default=None, min_length=5, max_length=2000)
    description: str | None = Field(default=None, max_length=4000)
    target_languages: list[SupportedLanguage] | None = Field(default=None, min_length=1, max_length=3)
    target_duration_seconds: int | None = Field(default=None, ge=15, le=1800)
    cost_limit_usd: Decimal | None = Field(default=None, gt=Decimal("0"), le=Decimal("500.00"))


class ProjectCounts(BaseModel):
    stories: int = 0
    story_sources: int = 0
    scenes: int = 0
    characters: int = 0
    video_jobs: int = 0
    generated_videos: int = 0
    narrations: int = 0
    subtitles: int = 0
    publishing_jobs: int = 0


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_id: UUID
    title: str
    topic_category: TopicCategory
    topic_query: str
    description: str | None
    primary_language: SupportedLanguage
    target_languages: list[str]
    video_format: VideoFormat
    target_duration_seconds: int
    status: ProjectStatus
    current_step: int
    cost_limit_usd: Decimal
    estimated_cost_usd: Decimal
    created_at: datetime
    updated_at: datetime


class ProjectDetailResponse(ProjectResponse):
    counts: ProjectCounts


class DashboardSummary(BaseModel):
    total_projects: int
    active_projects: int
    total_video_jobs: int
    total_estimated_cost_usd: Decimal


class ProjectListResponse(BaseModel):
    summary: DashboardSummary
    projects: list[ProjectResponse]
