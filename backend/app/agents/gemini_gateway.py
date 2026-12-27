"""Gemini API implementations for Research, Story, Character, Scene, Image, Translation, and Voice agents."""

from __future__ import annotations

import base64
import io
import logging
import wave

from google import genai
from google.genai import errors as genai_errors

from app.agents.base import (
    BaseCharacterProvider,
    BaseImageProvider,
    BaseQualityProvider,
    BaseResearchProvider,
    BaseSceneBreakdownProvider,
    BaseStoryProvider,
    BaseTranslationProvider,
    BaseVoiceProvider,
    EditorialQAResult,
    GeneratedCharacterProfile,
    GeneratedCharactersResult,
    GeneratedScenesResult,
    GeneratedScreenplay,
    ResearchFindings,
    TranslatedScriptResult,
)
from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class GeminiProviderError(Exception):
    """Raised when Gemini API calls fail or credentials are missing."""

    def __init__(self, message: str, *, not_configured: bool = False) -> None:
        super().__init__(message)
        self.message = message
        self.not_configured = not_configured


def _build_gemini_client(settings: Settings, *, api_version: str | None = None) -> genai.Client:
    if not settings.gemini_api_key:
        raise GeminiProviderError(
            "GEMINI_API_KEY is not configured. Add GEMINI_API_KEY to enable live Gemini AI agents.",
            not_configured=True,
        )
    http_options = {"api_version": api_version} if api_version else None
    return genai.Client(api_key=settings.gemini_api_key, http_options=http_options)


class GeminiResearchProvider(BaseResearchProvider):
    """Mythology research agent enforcing scriptural vs. regional/creative distinctions."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    async def research_topic(
        self,
        *,
        topic_query: str,
        category: str,
        use_web_grounding: bool = True,
    ) -> ResearchFindings:
        client = _build_gemini_client(self.settings)

        system_instruction = (
            "You are a scholarly Indian mythology research assistant for MYTHVERSE AI. "
            "Never invent mythology facts and present them as scripture. "
            "Explicitly separate every claim and citation into one of: "
            "primary_scripture, traditional_interpretation, regional_retelling, "
            "scholarly_interpretation, or creative_fictional_addition."
        )
        prompt = (
            f"Research the mythology topic below within domain '{category}'.\n"
            f"Topic Focus: {topic_query}\n\n"
            "Return structured findings with verified textual references (such as specific Parva/Kanda/Adhyaya "
            "where known), note regional variations separately, and classify every source accurately."
        )

        kwargs: dict = {
            "model": self.settings.gemini_research_model,
            "input": prompt,
            "system_instruction": system_instruction,
            "response_format": {
                "type": "text",
                "mime_type": "application/json",
                "schema": ResearchFindings.model_json_schema(),
            },
        }
        if use_web_grounding:
            kwargs["tools"] = [{"type": "google_search"}]

        try:
            interaction = client.interactions.create(**kwargs)
            if not interaction.output_text:
                raise GeminiProviderError("Gemini Research Agent returned an empty response.")
            return ResearchFindings.model_validate_json(interaction.output_text)
        except GeminiProviderError:
            raise
        except genai_errors.APIError as exc:
            logger.error("Gemini research API error: %s", exc)
            raise GeminiProviderError(f"Gemini Research API error: {exc.message}") from exc
        except Exception as exc:
            logger.error("Gemini research agent call failed: %s", exc)
            raise GeminiProviderError(f"Gemini Research API error: {exc}") from exc


class GeminiStoryProvider(BaseStoryProvider):
    """Screenplay authoring agent grounded in verified ResearchFindings."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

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
        client = _build_gemini_client(self.settings)

        system_instruction = (
            "You are a cinematic screenplay writer for MYTHVERSE AI. "
            "Write respectful, gripping visual scripts grounded strictly in the provided research. "
            "Any dramatic bridging dialogue must be clearly consistent with traditional context and never "
            "misrepresented as verbatim scripture."
        )
        prompt = (
            f"Domain: {category}\n"
            f"Topic Focus: {topic_query}\n"
            f"Language: {language}\n"
            f"Format: {video_format} (target duration ~{target_duration_seconds}s)\n"
            f"Director Notes: {director_notes or 'None'}\n\n"
            f"Verified Research Summary:\n{research.model_dump_json(indent=2)}\n\n"
            "Write an original cinematic screenplay in Markdown with scene headings, narration lines, "
            "and visual cues, plus a concise logline and moral takeaway."
        )

        try:
            interaction = client.interactions.create(
                model=self.settings.gemini_story_model,
                input=prompt,
                system_instruction=system_instruction,
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": GeneratedScreenplay.model_json_schema(),
                },
            )
            if not interaction.output_text:
                raise GeminiProviderError("Gemini Story Agent returned an empty screenplay.")
            return GeneratedScreenplay.model_validate_json(interaction.output_text)
        except GeminiProviderError:
            raise
        except genai_errors.APIError as exc:
            logger.error("Gemini story API error: %s", exc)
            raise GeminiProviderError(f"Gemini Story API error: {exc.message}") from exc
        except Exception as exc:
            logger.error("Gemini story agent call failed: %s", exc)
            raise GeminiProviderError(f"Gemini Story API error: {exc}") from exc


class GeminiCharacterProvider(BaseCharacterProvider):
    """Extracts consistent iconography and character style guides from a screenplay."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    async def extract_characters(
        self,
        *,
        screenplay_markdown: str,
        category: str,
    ) -> GeneratedCharactersResult:
        client = _build_gemini_client(self.settings)

        prompt = (
            f"Domain: {category}\n"
            "Analyze this screenplay and define consistent character visual bibles with traditional "
            "iconography, attire, color palette, and narration voice profiles:\n\n"
            f"{screenplay_markdown}"
        )

        try:
            interaction = client.interactions.create(
                model=self.settings.gemini_story_model,
                input=prompt,
                system_instruction=(
                    "You are a character design & iconography director for Indian mythology cinema. "
                    "Ensure sacred figures and historical settings follow respectful classical traditions."
                ),
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": GeneratedCharactersResult.model_json_schema(),
                },
            )
            if not interaction.output_text:
                raise GeminiProviderError("Gemini Character Agent returned an empty response.")
            return GeneratedCharactersResult.model_validate_json(interaction.output_text)
        except GeminiProviderError:
            raise
        except genai_errors.APIError as exc:
            logger.error("Gemini character API error: %s", exc)
            raise GeminiProviderError(f"Gemini Character API error: {exc.message}") from exc
        except Exception as exc:
            logger.error("Gemini character agent call failed: %s", exc)
            raise GeminiProviderError(f"Gemini Character API error: {exc}") from exc


class GeminiSceneBreakdownProvider(BaseSceneBreakdownProvider):
    """Breaks approved screenplays into timed 4-8s visual beats for Veo clip generation."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    async def breakdown_scenes(
        self,
        *,
        screenplay_markdown: str,
        characters: list[GeneratedCharacterProfile],
        video_format: str,
        target_duration_seconds: int,
    ) -> GeneratedScenesResult:
        client = _build_gemini_client(self.settings)
        clip_count = max(2, min(12, round(target_duration_seconds / 6)))
        char_summary = "\n".join(
            f"- {c.name}: {c.visual_style_prompt} ({c.attire_and_iconography})"
            for c in characters
        )

        prompt = (
            f"Format: {video_format}. Target total duration: ~{target_duration_seconds}s "
            f"(aim for ~{clip_count} sequential scenes, each 4-8 seconds).\n\n"
            f"Character Visual Bible:\n{char_summary or 'General narrator / atmospheric scenes'}\n\n"
            f"Approved Screenplay:\n{screenplay_markdown}\n\n"
            "Produce ordered scenes with crisp narration text, rich Veo visual prompts, setting descriptions, "
            "and cinematic camera direction."
        )

        try:
            interaction = client.interactions.create(
                model=self.settings.gemini_story_model,
                input=prompt,
                system_instruction=(
                    "You are a film director breaking an approved mythology screenplay into "
                    "individual 4-8 second scenes ready for Google Veo video generation."
                ),
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": GeneratedScenesResult.model_json_schema(),
                },
            )
            if not interaction.output_text:
                raise GeminiProviderError("Gemini Scene Agent returned an empty breakdown.")
            return GeneratedScenesResult.model_validate_json(interaction.output_text)
        except GeminiProviderError:
            raise
        except genai_errors.APIError as exc:
            logger.error("Gemini scene breakdown API error: %s", exc)
            raise GeminiProviderError(f"Gemini Scene API error: {exc.message}") from exc
        except Exception as exc:
            logger.error("Gemini scene breakdown agent call failed: %s", exc)
            raise GeminiProviderError(f"Gemini Scene API error: {exc}") from exc


class GeminiImageProvider(BaseImageProvider):
    """Generates scene and character reference images using Nano Banana 3 (gemini-nano-banana-3)."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    async def generate_reference_image(
        self,
        *,
        prompt: str,
        aspect_ratio: str,
    ) -> tuple[bytes, str]:
        client = _build_gemini_client(self.settings, api_version="v1beta")
        resolved_ratio = "9:16" if aspect_ratio in {"9:16", "youtube_shorts_9_16"} else "16:9"

        try:
            interaction = client.interactions.create(
                model="gemini-nano-banana-3",
                input=prompt,
                response_modalities=["image"],
                generation_config={"thinking_level": "medium"},
                response_format={
                    "type": "image",
                    "mime_type": "image/png",
                    "aspect_ratio": resolved_ratio,
                    "image_size": "1K",
                },
            )
            if not interaction.output_image or not interaction.output_image.data:
                raise GeminiProviderError("Image Agent did not return image bytes.")
            raw_bytes = base64.b64decode(interaction.output_image.data)
            mime_type = interaction.output_image.mime_type or "image/png"
            return raw_bytes, mime_type
        except GeminiProviderError:
            raise
        except genai_errors.APIError as exc:
            logger.error("Gemini image API error: %s", exc)
            raise GeminiProviderError(f"Gemini Image API error: {exc.message}") from exc
        except Exception as exc:
            logger.error("Gemini image agent call failed: %s", exc)
            raise GeminiProviderError(f"Gemini Image API error: {exc}") from exc


class GeminiTranslationProvider(BaseTranslationProvider):
    """Localizes mythology screenplays and scene narration into English, Hindi, or Kannada."""

    LANGUAGE_NAMES = {"en": "English", "hi": "Hindi (Devanagari script)", "kn": "Kannada (Kannada script)"}

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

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
        client = _build_gemini_client(self.settings)
        target_name = self.LANGUAGE_NAMES.get(target_language, target_language)
        scenes_block = "\n".join(f"Scene {num}: {txt}" for num, txt in scene_narrations)

        prompt = (
            f"Translate this mythology video screenplay from '{source_language}' into {target_name}.\n"
            "Preserve authentic Sanskrit/Indian epic proper nouns, scriptural reverence, and natural narrative cadence.\n\n"
            f"Title: {title}\n"
            f"Logline: {logline or ''}\n"
            f"Moral Takeaway: {moral_takeaway or ''}\n\n"
            f"Screenplay:\n{screenplay_markdown}\n\n"
            f"Scene Narrations to localize:\n{scenes_block or 'None'}"
        )

        try:
            interaction = client.interactions.create(
                model=self.settings.gemini_story_model,
                input=prompt,
                system_instruction=(
                    "You are an expert literary translator specializing in Indian epics across English, Hindi, and Kannada."
                ),
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": TranslatedScriptResult.model_json_schema(),
                },
            )
            if not interaction.output_text:
                raise GeminiProviderError("Gemini Translation Agent returned an empty response.")
            result = TranslatedScriptResult.model_validate_json(interaction.output_text)
            return result.model_copy(update={"target_language": target_language})
        except GeminiProviderError:
            raise
        except genai_errors.APIError as exc:
            logger.error("Gemini translation API error: %s", exc)
            raise GeminiProviderError(f"Gemini Translation API error: {exc.message}") from exc
        except Exception as exc:
            logger.error("Gemini translation agent call failed: %s", exc)
            raise GeminiProviderError(f"Gemini Translation API error: {exc}") from exc


class GeminiVoiceProvider(BaseVoiceProvider):
    """Generates narration audio using Gemini 3.8 Flash TTS (v1beta Interactions API)."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    @staticmethod
    def _measure_wav_duration(wav_bytes: bytes) -> float:
        try:
            with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
                frames = wf.getnframes()
                rate = wf.getframerate() or 24000
                return round(frames / float(rate), 2)
        except Exception:
            return 0.0

    async def synthesize_speech(
        self,
        *,
        text: str,
        language: str,
        voice_name: str,
        style_hint: str,
    ) -> tuple[bytes, str, float]:
        client = _build_gemini_client(self.settings, api_version="v1beta")

        try:
            interaction = client.interactions.create(
                model="gemini-3.8-flash-tts",
                input=[
                    {
                        "type": "user_input",
                        "content": [
                            {
                                "type": "text",
                                "text": text,
                                "annotations": [
                                    {
                                        "type": "speech_metadata",
                                        "style": style_hint,
                                    }
                                ],
                            }
                        ],
                    }
                ],
                response_format={"type": "audio"},
                generation_config={
                    "speech_config": [
                        {"voice": voice_name, "language": language},
                    ]
                },
            )
            if not interaction.output_audio or not interaction.output_audio.data:
                raise GeminiProviderError("Gemini TTS returned no audio payload.")
            audio_bytes = base64.b64decode(interaction.output_audio.data)
            mime_type = interaction.output_audio.mime_type or "audio/wav"
            duration = self._measure_wav_duration(audio_bytes)
            return audio_bytes, mime_type, duration
        except GeminiProviderError:
            raise
        except genai_errors.APIError as exc:
            logger.error("Gemini voice TTS API error: %s", exc)
            raise GeminiProviderError(f"Gemini Voice TTS API error: {exc.message}") from exc
        except Exception as exc:
            logger.error("Gemini voice TTS agent call failed: %s", exc)
            raise GeminiProviderError(f"Gemini Voice TTS API error: {exc}") from exc


class GeminiQualityProvider(BaseQualityProvider):
    """Evaluates scriptural faithfulness, coherence, and YouTube policy safety."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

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
        client = _build_gemini_client(self.settings)
        citations_text = "\n".join(f"- {c}" for c in source_citations) or "None supplied"
        prompt = (
            "Audit this Indian mythology video before YouTube publishing.\n"
            "Verify: (1) scriptural/traditional distinctions match citations without false attributions, "
            "(2) narrative pacing suits the target format, and (3) content adheres to YouTube advertiser/community guidelines.\n\n"
            f"Topic: {topic_query} ({category})\n"
            f"Format: {video_format}\n\n"
            f"Source Citations:\n{citations_text}\n\n"
            f"Screenplay:\n{screenplay_markdown[:3500]}\n\n"
            f"Subtitle Excerpt:\n{subtitle_excerpt or 'Not available'}"
        )

        try:
            interaction = client.interactions.create(
                model=self.settings.gemini_story_model,
                input=prompt,
                system_instruction=(
                    "You are a senior mythology scholar and YouTube broadcast compliance reviewer."
                ),
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": EditorialQAResult.model_json_schema(),
                },
            )
            if not interaction.output_text:
                raise GeminiProviderError("Gemini Quality Agent returned an empty audit.")
            return EditorialQAResult.model_validate_json(interaction.output_text)
        except GeminiProviderError:
            raise
        except genai_errors.APIError as exc:
            logger.error("Gemini quality API error: %s", exc)
            raise GeminiProviderError(f"Gemini Quality API error: {exc.message}") from exc
        except Exception as exc:
            logger.error("Gemini quality agent call failed: %s", exc)
            raise GeminiProviderError(f"Gemini Quality API error: {exc}") from exc
