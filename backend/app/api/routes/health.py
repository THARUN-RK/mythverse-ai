"""Health and live readiness endpoints verifying PostgreSQL connectivity."""

from datetime import datetime, timezone

from fastapi import APIRouter, Response, status

from app.core.config import get_settings
from app.database.session import check_database_health
from app.schemas.common import HealthResponse, IntegrationReadiness

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
@router.get("/api/health", response_model=HealthResponse)
def health_check(response: Response) -> HealthResponse:
    """Verify API liveness and real PostgreSQL database connectivity."""
    settings = get_settings()
    db_ok, _ = check_database_health()

    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    veo_ready = (
        settings.google_cloud_configured
        and settings.gcs_configured
        and settings.cloud_tasks_configured
    )

    return HealthResponse(
        status="healthy" if db_ok else "degraded",
        service=settings.app_name,
        environment=settings.app_env,
        phase=6,
        database="connected" if db_ok else "disconnected",
        veo_model_id=settings.vertex_veo_model_id,
        checks=IntegrationReadiness(
            postgres=db_ok,
            google_cloud_project=settings.google_cloud_configured,
            gemini_api=settings.gemini_configured,
            gcs_bucket=settings.gcs_configured,
            cloud_tasks=settings.cloud_tasks_configured,
            veo_ready=veo_ready,
            youtube_oauth=settings.youtube_configured,
        ),
        timestamp=datetime.now(timezone.utc),
    )
