"""Centralized environment-driven configuration using Pydantic Settings."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve repository root `.env` so running from `backend/` or repo root works consistently.
_CONFIG_PATH = Path(__file__).resolve()
ROOT_ENV_FILE = (
    (_CONFIG_PATH.parents[3] if len(_CONFIG_PATH.parents) > 3 else _CONFIG_PATH.parent)
    / ".env"
)

DEFAULT_DATABASE_URL = "postgresql+psycopg://mythverse:mythverse_dev@localhost:5432/mythverse_db"

SUPPORTED_VEO_MODELS: tuple[str, ...] = (
    "veo-3.1-fast-generate-001",
    "veo-3.1-generate-001",
    "veo-3.0-fast-generate-001",
    "veo-3.0-generate-001",
)


class Settings(BaseSettings):
    """Typed application settings loaded strictly from environment variables."""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_ENV_FILE) if ROOT_ENV_FILE.exists() else ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "MYTHVERSE AI"
    app_env: str = "development"
    app_debug: bool = False
    api_v1_prefix: str = "/api"
    frontend_origin: str = "http://localhost:5173"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    cors_origin_regex: str = ""

    # Security & Rate Limiting
    jwt_secret_key: str = "replace-with-strong-random-secret-at-least-32-chars"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 120
    rate_limit_per_minute: int = 120
    worker_shared_secret: str = "local-worker-dev-secret-change-in-production"

    # Database
    database_url: str = DEFAULT_DATABASE_URL
    db_echo: bool = False

    # Google Cloud (Phase 2 & Phase 6)
    gcp_project_id: str = ""
    gcp_region: str = "asia-south1"
    gcs_media_bucket: str = ""
    gcs_signed_url_ttl_minutes: int = 15
    local_media_dir: str = ""
    cloud_tasks_queue: str = "mythverse-video-jobs"
    cloud_run_worker_url: str = ""
    cloud_tasks_service_account_email: str = ""

    # AI Models (configurable, never hardcoded in service logic)
    gemini_api_key: str = ""
    gemini_research_model: str = "gemini-4-hydrogen"
    gemini_story_model: str = "gemini-4-hydrogen"
    gemini_image_model: str = "gemini-nano-banana-2.1"
    vertex_veo_model_id: str = "veo-3.1-fast-generate-001"
    veo_cost_estimate_per_clip_usd: float = 0.75
    default_project_cost_limit_usd: float = 10.0

    # YouTube OAuth (Phase 5)
    youtube_client_id: str = ""
    youtube_client_secret: str = ""
    youtube_redirect_uri: str = "http://localhost:8000/api/publishing/youtube/callback"

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: object) -> object:
        """Ensure PostgreSQL URLs from Render/Heroku/PaaS providers use the installed psycopg v3 driver."""
        if not isinstance(value, str):
            return value
        cleaned = value.strip()
        if not cleaned:
            return DEFAULT_DATABASE_URL
        if cleaned.startswith("postgres://"):
            return "postgresql+psycopg://" + cleaned[len("postgres://") :]
        if cleaned.startswith("postgresql://"):
            return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
        return cleaned

    @field_validator("frontend_origin", mode="before")
    @classmethod
    def normalize_frontend_origin(cls, value: object) -> object:
        """Fall back to local origin when FRONTEND_ORIGIN is left blank in PaaS forms."""
        if isinstance(value, str) and not value.strip():
            return "http://localhost:5173"
        return value

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_secret_key(cls, value: str, info) -> str:
        app_env = info.data.get("app_env", "development")
        if app_env == "production" and (
            not value or "replace-with" in value or len(value) < 32
        ):
            raise ValueError(
                "JWT_SECRET_KEY must be set to a strong 32+ character secret in production."
            )
        return value

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse comma-separated CORS origins cleanly."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def google_cloud_configured(self) -> bool:
        return bool(self.gcp_project_id)

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key)

    @property
    def gcs_configured(self) -> bool:
        return bool(self.gcs_media_bucket)

    @property
    def cloud_tasks_configured(self) -> bool:
        return bool(self.gcp_project_id and self.cloud_tasks_queue and self.cloud_run_worker_url)

    @property
    def youtube_configured(self) -> bool:
        return bool(self.youtube_client_id and self.youtube_client_secret)


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance for FastAPI dependency injection."""
    return Settings()
