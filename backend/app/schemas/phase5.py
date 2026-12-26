"""Pydantic schemas for Phase 5 QA, User Approval Gate, YouTube Publishing, and Analytics."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import PublishingStatus, QAStatus, SupportedLanguage


class QACheckItem(BaseModel):
    check_name: str
    passed: bool
    severity: Literal["critical", "warning", "info"]
    detail: str


class QARunRequest(BaseModel):
    include_ai_editorial_check: bool = False


class QAReportResponse(BaseModel):
    video_id: UUID
    project_id: UUID
    qa_status: QAStatus
    passed_critical_checks: bool
    checks: list[QACheckItem]
    editorial_audit_status: str
    editorial_audit: dict[str, Any] | None = None
    checked_at: datetime


class VideoApprovalRequest(BaseModel):
    approved: bool
    reviewer_notes: str | None = Field(default=None, max_length=1000)
    override_qa_warnings: bool = False


class YouTubeConnectRequest(BaseModel):
    authorization_code: str | None = Field(default=None, min_length=4, max_length=2048)
    state_token: str | None = None
    redirect_uri: str | None = Field(default=None, max_length=500)


class YouTubeConnectionStatusResponse(BaseModel):
    youtube_oauth_configured: bool
    connected: bool
    channel_id: str | None = None
    channel_title: str | None = None
    channel_handle: str | None = None
    scopes: list[str] = Field(default_factory=list)
    connected_at: datetime | None = None


class YouTubeConnectResponse(BaseModel):
    action: Literal["authorize_redirect", "connected"]
    authorization_url: str | None = None
    state_token: str | None = None
    connection: YouTubeConnectionStatusResponse


class YouTubeUploadRequest(BaseModel):
    project_id: UUID
    video_id: UUID
    title: str = Field(min_length=3, max_length=100)
    description: str = Field(min_length=5, max_length=5000)
    tags: list[str] = Field(default_factory=list, max_length=25)
    privacy_status: Literal["private", "unlisted", "public"] = "private"
    category_id: str = Field(default="27", min_length=1, max_length=10)


class PublishingJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    generated_video_id: UUID | None
    platform: str
    language: str
    title: str
    description: str | None
    tags: list[str] | None
    privacy_status: str
    status: PublishingStatus
    external_video_id: str | None
    external_url: str | None
    error_message: str | None
    published_at: datetime | None
    analytics_views: int
    analytics_likes: int
    analytics_comments: int
    analytics_synced_at: datetime | None
    created_at: datetime
    updated_at: datetime


class PublishingOverviewResponse(BaseModel):
    project_id: UUID
    youtube_connection: YouTubeConnectionStatusResponse
    jobs: list[PublishingJobResponse]


class SourceClassificationCount(BaseModel):
    classification: str
    count: int


class ServiceCostSummary(BaseModel):
    service_name: str
    operation_count: int
    total_cost_usd: Decimal


class PipelineProgressMetrics(BaseModel):
    current_step: int
    total_steps: int = 15
    completion_percentage: int
    project_status: str
    stories_count: int
    approved_stories_count: int
    sources_count: int
    characters_count: int
    scenes_count: int
    total_scene_duration_seconds: int


class VideoJobAnalyticsMetrics(BaseModel):
    total_jobs: int
    succeeded_jobs: int
    failed_jobs: int
    active_jobs: int
    total_retries: int
    success_rate_percentage: float
    avg_generation_seconds: float | None = None


class MultilingualCoverageMetrics(BaseModel):
    target_languages: list[SupportedLanguage]
    story_languages: list[str]
    subtitle_languages: list[str]
    narration_languages: list[str]
    render_languages: list[str]


class YouTubeAnalyticsSummary(BaseModel):
    published_videos_count: int
    total_views: int
    total_likes: int
    total_comments: int
    live_sync_attempted: bool
    live_sync_status: str
    videos: list[PublishingJobResponse]


class ProjectAnalyticsResponse(BaseModel):
    project_id: UUID
    project_title: str
    topic_category: str
    video_format: str
    estimated_cost_usd: Decimal
    cost_limit_usd: Decimal
    pipeline: PipelineProgressMetrics
    source_breakdown: list[SourceClassificationCount]
    video_jobs: VideoJobAnalyticsMetrics
    multilingual: MultilingualCoverageMetrics
    qa_passed_videos: int
    qa_flagged_videos: int
    user_approved_videos: int
    cost_by_service: list[ServiceCostSummary]
    youtube: YouTubeAnalyticsSummary
