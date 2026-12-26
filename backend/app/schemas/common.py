"""Shared response schemas for health checks and metadata."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class IntegrationReadiness(BaseModel):
    postgres: bool
    google_cloud_project: bool
    gemini_api: bool
    gcs_bucket: bool
    cloud_tasks: bool = False
    veo_ready: bool = False
    youtube_oauth: bool = False


class HealthResponse(BaseModel):
    status: Literal["healthy", "degraded"]
    service: str
    environment: str
    phase: int
    database: Literal["connected", "disconnected"]
    veo_model_id: str
    checks: IntegrationReadiness
    timestamp: datetime


class MessageResponse(BaseModel):
    message: str
