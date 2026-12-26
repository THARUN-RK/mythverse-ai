"""Google Veo via Vertex AI using the official Google Gen AI Python SDK."""

from __future__ import annotations

import logging
from typing import Any

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.agents.base import BaseVideoGenerationProvider
from app.core.config import SUPPORTED_VEO_MODELS, Settings, get_settings

logger = logging.getLogger(__name__)


class VeoProviderError(Exception):
    """Structured error raised by Vertex AI Veo operations."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.message = message
        self.retryable = retryable


class VertexAIVeoProvider(BaseVideoGenerationProvider):
    """Vertex AI Veo client built on google-genai with Application Default Credentials."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client: genai.Client | None = None

    def _get_client(self) -> genai.Client:
        if self._client is None:
            if not self.settings.gcp_project_id:
                raise VeoProviderError(
                    "GCP_PROJECT_ID must be configured for Vertex AI Veo.",
                    retryable=False,
                )
            try:
                self._client = genai.Client(
                    vertexai=True,
                    project=self.settings.gcp_project_id,
                    location=self.settings.gcp_region,
                )
            except Exception as exc:
                raise VeoProviderError(
                    f"Failed to initialize Vertex AI GenAI client with ADC: {exc}",
                    retryable=False,
                ) from exc
        return self._client

    @staticmethod
    def validate_model_id(model_id: str) -> str:
        if model_id not in SUPPORTED_VEO_MODELS:
            raise VeoProviderError(
                f"Unsupported Veo model '{model_id}'. Allowed: {', '.join(SUPPORTED_VEO_MODELS)}",
                retryable=False,
            )
        return model_id

    @staticmethod
    def map_aspect_ratio(video_format_or_ratio: str) -> str:
        if video_format_or_ratio in {"9:16", "youtube_shorts_9_16"}:
            return "9:16"
        return "16:9"

    async def submit_clip_job(
        self,
        *,
        prompt: str,
        model_id: str,
        aspect_ratio: str,
        duration_seconds: int,
        reference_image_uri: str | None = None,
        output_gcs_uri: str | None = None,
        negative_prompt: str | None = None,
    ) -> str:
        """Submit an asynchronous Veo generation request and return the Vertex AI operation ID."""
        resolved_model = self.validate_model_id(model_id)
        resolved_ratio = self.map_aspect_ratio(aspect_ratio)
        # Veo clips currently support short durations (4-8s per generated clip before assembly).
        clamped_duration = max(4, min(int(duration_seconds), 8))

        source_kwargs: dict[str, Any] = {"prompt": prompt}
        if reference_image_uri:
            source_kwargs["image"] = types.Image(gcs_uri=reference_image_uri)

        config_kwargs: dict[str, Any] = {
            "number_of_videos": 1,
            "aspect_ratio": resolved_ratio,
            "duration_seconds": clamped_duration,
            "enhance_prompt": True,
        }
        if output_gcs_uri:
            config_kwargs["output_gcs_uri"] = output_gcs_uri
        if negative_prompt:
            config_kwargs["negative_prompt"] = negative_prompt

        client = self._get_client()
        try:
            operation = client.models.generate_videos(
                model=resolved_model,
                source=types.GenerateVideosSource(**source_kwargs),
                config=types.GenerateVideosConfig(**config_kwargs),
            )
        except genai_errors.APIError as exc:
            status_code = getattr(exc, "code", None)
            retryable = status_code in {429, 500, 502, 503, 504}
            logger.error("Vertex AI Veo submission API error (%s): %s", status_code, exc)
            raise VeoProviderError(
                f"Vertex AI Veo API error ({status_code}): {exc.message}",
                retryable=retryable,
            ) from exc
        except Exception as exc:
            logger.exception("Unexpected error submitting Veo generation job")
            raise VeoProviderError(
                f"Unexpected Vertex AI Veo submission failure: {exc}",
                retryable=True,
            ) from exc

        if not operation.name:
            raise VeoProviderError(
                "Vertex AI Veo returned an operation without a trackable operation name.",
                retryable=False,
            )
        return operation.name

    async def poll_operation(self, operation_id: str) -> dict[str, Any]:
        """Poll a Vertex AI Veo long-running operation by operation name."""
        client = self._get_client()
        try:
            operation = client.operations.get(types.GenerateVideosOperation(name=operation_id))
        except genai_errors.APIError as exc:
            status_code = getattr(exc, "code", None)
            retryable = status_code in {429, 500, 502, 503, 504}
            raise VeoProviderError(
                f"Vertex AI operation poll error ({status_code}): {exc.message}",
                retryable=retryable,
            ) from exc
        except Exception as exc:
            raise VeoProviderError(
                f"Failed to poll Vertex AI operation: {exc}",
                retryable=True,
            ) from exc

        done = bool(operation.done)
        error_msg: str | None = None
        if operation.error:
            error_msg = str(operation.error)

        video_uri: str | None = None
        video_bytes: bytes | None = None
        mime_type: str | None = None

        response = getattr(operation, "response", None) or getattr(operation, "result", None)
        generated_videos = getattr(response, "generated_videos", None) if response else None
        if generated_videos:
            first_video = getattr(generated_videos[0], "video", None)
            if first_video is not None:
                video_uri = getattr(first_video, "uri", None)
                video_bytes = getattr(first_video, "video_bytes", None)
                mime_type = getattr(first_video, "mime_type", None) or "video/mp4"

        return {
            "done": done,
            "error": error_msg,
            "video_uri": video_uri,
            "video_bytes": video_bytes,
            "mime_type": mime_type,
        }
