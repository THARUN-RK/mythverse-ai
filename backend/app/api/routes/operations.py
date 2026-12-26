"""Cost monitoring ledger and API provider readiness endpoints."""

from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import SUPPORTED_VEO_MODELS, get_settings
from app.database.session import get_db
from app.models.enums import UserRole
from app.models.project import Project
from app.models.usage import UsageRecord
from app.models.user import User
from app.schemas.video import (
    ApiSettingsResponse,
    CostMonitoringResponse,
    ProjectCostBreakdown,
    ProviderReadinessDetail,
    UsageRecordResponse,
)

router = APIRouter(tags=["Operations"])


@router.get("/api/cost", response_model=CostMonitoringResponse)
def get_cost_monitoring_route(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CostMonitoringResponse:
    """Return real PostgreSQL usage records and per-project cost guardrails."""
    proj_stmt = select(Project).order_by(Project.created_at.desc())
    usage_stmt = select(UsageRecord).order_by(UsageRecord.created_at.desc()).limit(100)

    if current_user.role != UserRole.ADMIN:
        proj_stmt = proj_stmt.where(Project.owner_id == current_user.id)
        usage_stmt = usage_stmt.where(UsageRecord.user_id == current_user.id)

    projects = list(db.scalars(proj_stmt).all())
    records = list(db.scalars(usage_stmt).all())

    breakdown = [
        ProjectCostBreakdown(
            project_id=p.id,
            project_title=p.title,
            cost_limit_usd=p.cost_limit_usd,
            estimated_cost_usd=p.estimated_cost_usd,
            remaining_budget_usd=max(Decimal("0.0000"), p.cost_limit_usd - p.estimated_cost_usd),
        )
        for p in projects
    ]

    total_spent = sum((p.estimated_cost_usd for p in projects), Decimal("0.0000"))
    total_limit = sum((p.cost_limit_usd for p in projects), Decimal("0.0000"))

    return CostMonitoringResponse(
        total_estimated_cost_usd=total_spent,
        total_cost_limit_usd=total_limit,
        projects=breakdown,
        records=[UsageRecordResponse.model_validate(r) for r in records],
    )


@router.get("/api/settings/providers", response_model=ApiSettingsResponse)
def get_provider_settings_route(
    current_user: User = Depends(get_current_user),
) -> ApiSettingsResponse:
    """Return non-sensitive AI/cloud provider configuration and readiness status."""
    _ = current_user
    settings = get_settings()
    veo_ready = settings.google_cloud_configured and settings.gcs_configured and settings.cloud_tasks_configured

    return ApiSettingsResponse(
        gcp_project_id_configured=settings.google_cloud_configured,
        gcp_region=settings.gcp_region,
        gcs_bucket_configured=settings.gcs_configured,
        cloud_tasks_queue=settings.cloud_tasks_queue,
        cloud_run_worker_configured=bool(settings.cloud_run_worker_url),
        active_veo_model_id=settings.vertex_veo_model_id,
        supported_veo_models=list(SUPPORTED_VEO_MODELS),
        veo_cost_estimate_per_clip_usd=settings.veo_cost_estimate_per_clip_usd,
        default_project_cost_limit_usd=settings.default_project_cost_limit_usd,
        readiness=ProviderReadinessDetail(
            google_cloud_project=settings.google_cloud_configured,
            gcs_bucket=settings.gcs_configured,
            cloud_tasks=settings.cloud_tasks_configured,
            gemini_api=settings.gemini_configured,
            veo_ready=veo_ready,
            youtube_oauth=settings.youtube_configured,
        ),
    )
