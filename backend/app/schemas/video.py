"""Pydantic schemas for Veo video jobs, media signed URLs, cost monitoring, and API settings."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import GeneratedVideoType, QAStatus, VideoJobStatus


class VideoGenerateRequest(BaseModel):
    project_id: UUID
    scene_id: UUID | None = None
    prompt: str = Field(min_length=10, max_length=3000)
    model_id: str | None = Field(default=None, max_length=100)
    duration_seconds: int = Field(default=6, ge=4, le=8)
    negative_prompt: str | None = Field(default=None, max_length=1000)
    reference_image_gcs_uri: str | None = Field(default=None, max_length=500)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=128)
    max_attempts: int = Field(default=3, ge=1, le=5)
    timeout_seconds: int = Field(default=600, ge=60, le=1800)


class VideoJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    scene_id: UUID | None
    idempotency_key: str
    provider: str
    model_id: str
    prompt: str
    veo_operation_id: str | None
    cloud_task_name: str | None
    generation_status: VideoJobStatus
    attempt_count: int
    max_attempts: int
    timeout_seconds: int
    output_gcs_uri: str | None
    signed_video_url: str | None = None
    error_message: str | None
    generation_cost_estimate: Decimal
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class VideoJobListResponse(BaseModel):
    project_id: UUID
    jobs: list[VideoJobResponse]


class MediaAssetItem(BaseModel):
    id: UUID
    media_kind: str
    title: str
    language: str
    aspect_ratio: str | None = None
    video_type: GeneratedVideoType | None = None
    qa_status: QAStatus | None = None
    gcs_uri: str
    signed_url: str | None = None
    created_at: datetime


class ProjectMediaResponse(BaseModel):
    project_id: UUID
    gcs_bucket_configured: bool
    items: list[MediaAssetItem]


class UsageRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    service_name: str
    operation_type: str
    model_id: str | None
    units: Decimal
    unit_label: str
    estimated_cost_usd: Decimal
    metadata_json: dict[str, Any] | None
    created_at: datetime


class ProjectCostBreakdown(BaseModel):
    project_id: UUID
    project_title: str
    cost_limit_usd: Decimal
    estimated_cost_usd: Decimal
    remaining_budget_usd: Decimal


class CostMonitoringResponse(BaseModel):
    total_estimated_cost_usd: Decimal
    total_cost_limit_usd: Decimal
    projects: list[ProjectCostBreakdown]
    records: list[UsageRecordResponse]


class ProviderReadinessDetail(BaseModel):
    google_cloud_project: bool
    gcs_bucket: bool
    cloud_tasks: bool
    gemini_api: bool
    veo_ready: bool
    youtube_oauth: bool = False


class ApiSettingsResponse(BaseModel):
    gcp_project_id_configured: bool
    gcp_region: str
    gcs_bucket_configured: bool
    cloud_tasks_queue: str
    cloud_run_worker_configured: bool
    active_veo_model_id: str
    supported_veo_models: list[str]
    veo_cost_estimate_per_clip_usd: float
    default_project_cost_limit_usd: float
    readiness: ProviderReadinessDetail


class VeoModelUpdateRequest(BaseModel):
    model_id: str = Field(min_length=3, max_length=100)
