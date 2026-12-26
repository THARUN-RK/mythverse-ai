"""Pydantic schemas for stories, classified mythology sources, scenes, and characters."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import SourceClassification, StoryApprovalStatus


class StoryGenerateRequest(BaseModel):
    project_id: UUID
    custom_instructions: str | None = Field(default=None, max_length=2000)
    use_web_grounding: bool = True


class StorySourceCreate(BaseModel):
    source_title: str = Field(min_length=2, max_length=300)
    classification: SourceClassification
    citation_reference: str | None = Field(default=None, max_length=300)
    source_url: str | None = Field(default=None, max_length=500)
    excerpt_summary: str = Field(min_length=5, max_length=4000)
    confidence_score: float | None = Field(default=0.9, ge=0.0, le=1.0)


class StorySourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    story_id: UUID | None
    source_title: str
    classification: SourceClassification
    citation_reference: str | None
    source_url: str | None
    excerpt_summary: str
    confidence_score: float | None
    created_at: datetime


class StoryCreateManualRequest(BaseModel):
    project_id: UUID
    title: str = Field(min_length=3, max_length=250)
    logline: str | None = Field(default=None, max_length=1500)
    screenplay_markdown: str = Field(min_length=20)
    moral_takeaway: str | None = Field(default=None, max_length=1500)
    language: str = Field(default="en", max_length=16)
    sources: list[StorySourceCreate] = Field(default_factory=list)


class StoryUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=250)
    logline: str | None = Field(default=None, max_length=1500)
    screenplay_markdown: str | None = Field(default=None, min_length=20)
    moral_takeaway: str | None = Field(default=None, max_length=1500)


class StoryApprovalRequest(BaseModel):
    approved: bool = True


class StoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    version: int
    language: str
    title: str
    logline: str | None
    screenplay_markdown: str
    moral_takeaway: str | None
    accuracy_review_status: StoryApprovalStatus
    is_approved_for_video: bool
    approved_at: datetime | None
    created_at: datetime
    updated_at: datetime
    sources: list[StorySourceResponse] = Field(default_factory=list)


class ProjectStoriesResponse(BaseModel):
    project_id: UUID
    stories: list[StoryResponse]
    sources: list[StorySourceResponse]


class SceneGenerateRequest(BaseModel):
    project_id: UUID
    story_id: UUID | None = None
    require_approved_story: bool = True


class SceneUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    setting_description: str | None = Field(default=None, min_length=5)
    narration_text: str | None = Field(default=None, min_length=2)
    visual_prompt: str | None = Field(default=None, min_length=5)
    camera_direction: str | None = Field(default=None, max_length=200)
    duration_seconds: int | None = Field(default=None, ge=4, le=8)


class SceneResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    story_id: UUID | None
    scene_number: int
    title: str
    setting_description: str
    narration_text: str
    visual_prompt: str
    camera_direction: str | None
    duration_seconds: int
    reference_image_gcs_uri: str | None
    signed_reference_image_url: str | None = None
    created_at: datetime
    updated_at: datetime


class SceneListResponse(BaseModel):
    project_id: UUID
    scenes: list[SceneResponse]


class CharacterReferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    character_id: UUID
    reference_type: str
    prompt_used: str | None
    gcs_uri: str
    signed_url: str | None = None
    created_at: datetime


class CharacterCreateRequest(BaseModel):
    project_id: UUID
    name: str = Field(min_length=1, max_length=150)
    role_in_story: str | None = Field(default=None, max_length=150)
    canonical_description: str = Field(min_length=5)
    visual_style_prompt: str = Field(min_length=5)
    attire_and_iconography: str | None = None
    voice_profile: str | None = Field(default=None, max_length=120)


class CharacterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    name: str
    role_in_story: str | None
    canonical_description: str
    visual_style_prompt: str
    attire_and_iconography: str | None
    voice_profile: str | None
    references: list[CharacterReferenceResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class CharacterListResponse(BaseModel):
    project_id: UUID
    characters: list[CharacterResponse]


class SceneAndCharacterGenerationResponse(BaseModel):
    project_id: UUID
    story_id: UUID
    characters: list[CharacterResponse]
    scenes: list[SceneResponse]
