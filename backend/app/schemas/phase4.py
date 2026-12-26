"""Pydantic schemas for multilingual translation, subtitles, voice narration, and FFmpeg rendering."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import GeneratedVideoType, QAStatus, SupportedLanguage
from app.schemas.story import StoryResponse


class TranslationGenerateRequest(BaseModel):
    project_id: UUID
    story_id: UUID | None = None
    target_languages: list[SupportedLanguage] = Field(
        default_factory=lambda: [
            SupportedLanguage.ENGLISH,
            SupportedLanguage.HINDI,
            SupportedLanguage.KANNADA,
        ],
        min_length=1,
        max_length=3,
    )


class SubtitleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    language: str
    format: str
    content: str | None
    gcs_uri: str | None
    signed_url: str | None = None
    created_at: datetime
    updated_at: datetime


class SubtitleManualCreateRequest(BaseModel):
    project_id: UUID
    language: SupportedLanguage
    format: str = Field(default="srt", pattern="^(srt|vtt)$")
    content: str = Field(min_length=5)


class TranslationGenerateResponse(BaseModel):
    project_id: UUID
    translated_stories: list[StoryResponse]
    subtitles: list[SubtitleResponse]


class TranslationOverviewResponse(BaseModel):
    project_id: UUID
    stories: list[StoryResponse]
    subtitles: list[SubtitleResponse]


class VoiceGenerateRequest(BaseModel):
    project_id: UUID
    language: SupportedLanguage = SupportedLanguage.ENGLISH
    voice_name: str = Field(default="Kore", min_length=2, max_length=100)
    style_hint: str = Field(
        default="Dignified, warm, cinematic documentary narrator",
        min_length=3,
        max_length=300,
    )
    scene_id: UUID | None = None
    custom_text: str | None = Field(default=None, min_length=5, max_length=5000)


class NarrationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    scene_id: UUID | None
    language: str
    voice_name: str
    script_text: str
    duration_seconds: float | None
    gcs_uri: str | None
    signed_audio_url: str | None = None
    status: str
    created_at: datetime
    updated_at: datetime


class NarrationListResponse(BaseModel):
    project_id: UUID
    narrations: list[NarrationResponse]


class RenderRequest(BaseModel):
    language: SupportedLanguage = SupportedLanguage.ENGLISH
    include_subtitles: bool = True
    bgm_volume: float = Field(default=0.18, ge=0.0, le=1.0)


class GeneratedVideoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    video_job_id: UUID | None
    language: str
    video_type: GeneratedVideoType
    aspect_ratio: str
    duration_seconds: float | None
    resolution: str | None
    gcs_uri: str
    signed_video_url: str | None = None
    qa_status: QAStatus
    qa_report: dict[str, Any] | None
    user_approved: bool
    approved_at: datetime | None
    created_at: datetime
    updated_at: datetime


class RenderOverviewResponse(BaseModel):
    project_id: UUID
    ffmpeg_available: bool
    videos: list[GeneratedVideoResponse]
