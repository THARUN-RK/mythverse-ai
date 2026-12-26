"""Provider-agnostic AI agent contracts and structured outputs for modular pipelines."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import SourceClassification


class StructuredSourceCitation(BaseModel):
    source_title: str = Field(min_length=2, max_length=300)
    classification: SourceClassification
    citation_reference: str | None = Field(default=None, max_length=300)
    source_url: str | None = Field(default=None, max_length=500)
    excerpt_summary: str = Field(min_length=5)
    confidence_score: float = Field(default=0.85, ge=0.0, le=1.0)


class ResearchFindings(BaseModel):
    topic_summary: str
    historical_context: str
    scriptural_facts: list[str]
    regional_or_traditional_variations: list[str]
    creative_dramatic_notes: list[str]
    sources: list[StructuredSourceCitation] = Field(min_length=1)


class GeneratedScreenplay(BaseModel):
    title: str = Field(min_length=3, max_length=250)
    logline: str
    screenplay_markdown: str = Field(min_length=20)
    moral_takeaway: str


class GeneratedCharacterProfile(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    role_in_story: str = Field(max_length=150)
    canonical_description: str
    visual_style_prompt: str
    attire_and_iconography: str
    voice_profile: str


class GeneratedCharactersResult(BaseModel):
    characters: list[GeneratedCharacterProfile]


class GeneratedSceneBeat(BaseModel):
    scene_number: int = Field(ge=1)
    title: str = Field(min_length=2, max_length=200)
    setting_description: str
    narration_text: str
    visual_prompt: str
    camera_direction: str
    duration_seconds: int = Field(default=6, ge=4, le=8)


class GeneratedScenesResult(BaseModel):
    scenes: list[GeneratedSceneBeat] = Field(min_length=1)


@dataclass(frozen=True)
class AgentExecutionContext:
    """Shared context passed to any pipeline agent."""

    project_id: str
    user_id: str
    language: str
    metadata: dict[str, Any] = field(default_factory=dict)


class BaseResearchProvider(ABC):
    """Contract for mythology research providers (Gemini + Search grounding)."""

    @abstractmethod
    async def research_topic(
        self,
        *,
        topic_query: str,
        category: str,
        use_web_grounding: bool = True,
    ) -> ResearchFindings:
        """Return structured findings with mandatory SourceClassification citations."""


class BaseStoryProvider(ABC):
    """Contract for original screenplay authoring providers."""

    @abstractmethod
    async def write_screenplay(
        self,
        *,
        topic_query: str,
        category: str,
        language: str,
        video_format: str,
        target_duration_seconds: int,
        research: ResearchFindings,
        director_notes: str | None = None,
    ) -> GeneratedScreenplay:
        """Return a screenplay faithful to verified scriptural/traditional distinctions."""


class BaseCharacterProvider(ABC):
    """Contract for canonical character extraction and iconography guidelines."""

    @abstractmethod
    async def extract_characters(
        self,
        *,
        screenplay_markdown: str,
        category: str,
    ) -> GeneratedCharactersResult:
        """Extract canonical characters and visual prompts from an approved screenplay."""


class BaseSceneBreakdownProvider(ABC):
    """Contract for breaking a screenplay into timed visual beats."""

    @abstractmethod
    async def breakdown_scenes(
        self,
        *,
        screenplay_markdown: str,
        characters: list[GeneratedCharacterProfile],
        video_format: str,
        target_duration_seconds: int,
    ) -> GeneratedScenesResult:
        """Return ordered scenes suitable for Veo clip generation."""


class BaseImageProvider(ABC):
    """Contract for scene and character reference image generation."""

    @abstractmethod
    async def generate_reference_image(
        self,
        *,
        prompt: str,
        aspect_ratio: str,
    ) -> tuple[bytes, str]:
        """Generate an image and return (raw_bytes, mime_type)."""


class TranslatedSceneLine(BaseModel):
    scene_number: int = Field(ge=1)
    translated_narration: str


class TranslatedScriptResult(BaseModel):
    target_language: str
    title: str = Field(min_length=2, max_length=250)
    logline: str
    screenplay_markdown: str = Field(min_length=10)
    moral_takeaway: str
    scene_narrations: list[TranslatedSceneLine] = Field(default_factory=list)


class BaseTranslationProvider(ABC):
    """Contract for culturally faithful mythology localization (EN / HI / KN)."""

    @abstractmethod
    async def translate_script(
        self,
        *,
        title: str,
        logline: str | None,
        screenplay_markdown: str,
        moral_takeaway: str | None,
        source_language: str,
        target_language: str,
        scene_narrations: list[tuple[int, str]],
    ) -> TranslatedScriptResult:
        """Translate screenplay and scene narration lines into target language."""


class BaseVoiceProvider(ABC):
    """Contract for multilingual TTS narration synthesis."""

    @abstractmethod
    async def synthesize_speech(
        self,
        *,
        text: str,
        language: str,
        voice_name: str,
        style_hint: str,
    ) -> tuple[bytes, str, float]:
        """Synthesize audio and return (audio_bytes, mime_type, duration_seconds)."""


class EditorialQAResult(BaseModel):
    scriptural_faithfulness_score: float = Field(ge=0.0, le=1.0)
    narrative_coherence_score: float = Field(ge=0.0, le=1.0)
    youtube_policy_safe: bool
    summary: str
    warnings: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


class BaseQualityProvider(ABC):
    """Contract for AI editorial, cultural accuracy, and policy QA review."""

    @abstractmethod
    async def evaluate_project(
        self,
        *,
        topic_query: str,
        category: str,
        screenplay_markdown: str,
        source_citations: list[str],
        subtitle_excerpt: str | None,
        video_format: str,
    ) -> EditorialQAResult:
        """Review screenplay, citations, and video context before publishing."""


class YouTubeChannelInfo(BaseModel):
    channel_id: str
    channel_title: str
    channel_handle: str | None = None


class YouTubeTokenBundle(BaseModel):
    access_token: str
    refresh_token: str | None = None
    expires_in: int | None = None
    scope: str = ""


class YouTubeUploadResult(BaseModel):
    external_video_id: str
    external_url: str
    privacy_status: str


class YouTubeVideoStats(BaseModel):
    external_video_id: str
    views: int = 0
    likes: int = 0
    comments: int = 0


class BaseYouTubePublisher(ABC):
    """Contract for YouTube OAuth2 token exchange, channel verification, upload, and analytics."""

    @abstractmethod
    async def exchange_code(self, *, code: str, redirect_uri: str) -> YouTubeTokenBundle:
        """Exchange authorization code for OAuth tokens."""

    @abstractmethod
    async def refresh_access_token(self, *, refresh_token: str) -> YouTubeTokenBundle:
        """Refresh an expired YouTube OAuth access token."""

    @abstractmethod
    async def fetch_channel_info(self, *, access_token: str) -> YouTubeChannelInfo:
        """Fetch the authorized user's primary YouTube channel."""

    @abstractmethod
    async def upload_video(
        self,
        *,
        access_token: str,
        video_file_path: str,
        title: str,
        description: str,
        tags: list[str],
        privacy_status: str,
        category_id: str = "27",
    ) -> YouTubeUploadResult:
        """Upload a rendered MP4 file to YouTube via Data API v3."""

    @abstractmethod
    async def fetch_video_statistics(
        self,
        *,
        access_token: str,
        video_id: str,
    ) -> YouTubeVideoStats:
        """Fetch live view, like, and comment counts from YouTube Data API v3."""


class BaseVideoGenerationProvider(ABC):
    """Contract for video clip generators (Vertex AI Veo in Phase 2, extensible later)."""

    @abstractmethod
    async def submit_clip_job(
        self,
        *,
        prompt: str,
        model_id: str,
        aspect_ratio: str,
        duration_seconds: int,
        reference_image_uri: str | None = None,
    ) -> str:
        """Submit an async clip generation request and return the provider operation ID."""

    @abstractmethod
    async def poll_operation(self, operation_id: str) -> dict[str, Any]:
        """Check status of an async generation operation."""
