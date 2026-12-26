"""Typed worker task payload schemas for Cloud Tasks dispatch (Phase 2 & 4)."""

from pydantic import BaseModel, Field


class VideoJobDispatchPayload(BaseModel):
    """Payload dispatched to Cloud Tasks -> Cloud Run Worker for Veo generation."""

    job_id: str
    project_id: str
    scene_id: str | None = None
    idempotency_key: str
    model_id: str
    attempt: int = Field(default=1, ge=1)
    max_attempts: int = Field(default=3, ge=1)
