"""Quality Agent and User Video Approval Gate service (Workflow Steps 13 & 14)."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.base import BaseQualityProvider
from app.agents.gemini_gateway import GeminiQualityProvider
from app.core.config import Settings, get_settings
from app.models.enums import (
    GeneratedVideoType,
    ProjectStatus,
    QAStatus,
    UserRole,
    VideoFormat,
)
from app.models.media import Narration, Subtitle
from app.models.project import Project
from app.models.story import Story, StorySource
from app.models.usage import UsageRecord
from app.models.user import User
from app.models.video import GeneratedVideo
from app.schemas.phase4 import GeneratedVideoResponse
from app.schemas.phase5 import (
    QACheckItem,
    QAReportResponse,
    QARunRequest,
    VideoApprovalRequest,
)
from app.services.gcs_service import GCSStorageService
from app.services.project_service import ProjectAccessDeniedError, ProjectNotFoundError


class VideoNotFoundError(Exception):
    """Raised when a target GeneratedVideo row does not exist for this project."""


class VideoApprovalError(Exception):
    """Raised when a user tries to approve a video that failed critical QA without override."""


def _authorize_project(db: Session, project_id: UUID, current_user: User) -> Project:
    project = db.scalar(select(Project).where(Project.id == project_id))
    if project is None:
        raise ProjectNotFoundError("Project not found.")
    if (
        project.owner_id != current_user.id
        and current_user.role not in {UserRole.ADMIN, UserRole.REVIEWER}
    ):
        raise ProjectAccessDeniedError("You do not have permission to access this project.")
    return project


def _expected_resolution(video_format: VideoFormat) -> str:
    if video_format == VideoFormat.YOUTUBE_SHORTS_9_16:
        return "1080x1920"
    return "1920x1080"


async def run_quality_check(
    db: Session,
    project_id: UUID,
    video_id: UUID,
    current_user: User,
    payload: QARunRequest,
    *,
    quality_provider: BaseQualityProvider | None = None,
    gcs_service: GCSStorageService | None = None,
    settings: Settings | None = None,
) -> QAReportResponse:
    """Execute deterministic technical QA and optional Gemini cultural/policy editorial audit."""
    cfg = settings or get_settings()
    gcs = gcs_service or GCSStorageService(cfg)
    project = _authorize_project(db, project_id, current_user)
    video = db.scalar(
        select(GeneratedVideo).where(
            GeneratedVideo.id == video_id,
            GeneratedVideo.project_id == project.id,
        )
    )
    if video is None:
        raise VideoNotFoundError("Generated video not found for this project.")

    expected_res = _expected_resolution(project.video_format)
    approved_story = db.scalar(
        select(Story)
        .where(Story.project_id == project.id, Story.is_approved_for_video.is_(True))
        .order_by(Story.version.desc())
    )
    fallback_story = approved_story or db.scalar(
        select(Story).where(Story.project_id == project.id).order_by(Story.version.desc())
    )
    sources = list(
        db.scalars(select(StorySource).where(StorySource.project_id == project.id)).all()
    )
    narration = db.scalar(
        select(Narration).where(
            Narration.project_id == project.id,
            Narration.language == video.language,
        )
    )
    subtitle = db.scalar(
        select(Subtitle).where(
            Subtitle.project_id == project.id,
            Subtitle.language == video.language,
        )
    )

    checks: list[QACheckItem] = []

    # 1. Storage URI validity
    has_gcs = video.gcs_uri.startswith("gs://")
    has_local = video.gcs_uri.startswith("local://") and gcs.local_file_exists(video.gcs_uri)
    storage_ok = has_gcs or has_local
    storage_detail = (
        f"Output stored in private GCS object: {video.gcs_uri}"
        if has_gcs
        else (
            f"Output stored in signed local fallback media storage: {video.gcs_uri}"
            if has_local
            else "Missing valid gs:// or existing local:// storage URI for video asset."
        )
    )
    checks.append(
        QACheckItem(
            check_name="storage_uri_present",
            passed=storage_ok,
            severity="critical",
            detail=storage_detail,
        )
    )

    # 2. Video resolution check matching target format
    res_ok = video.resolution == expected_res
    checks.append(
        QACheckItem(
            check_name="resolution_matches_format",
            passed=res_ok,
            severity="critical",
            detail=(
                f"Resolution {video.resolution} matches target {project.video_format.value} ({expected_res})."
                if res_ok
                else f"Expected {expected_res} for {project.video_format.value}, got '{video.resolution or 'unknown'}'."
            ),
        )
    )

    # 3. Duration check (must be > 0, Shorts capped at 180s)
    dur = float(video.duration_seconds or 0.0)
    is_shorts = project.video_format == VideoFormat.YOUTUBE_SHORTS_9_16
    dur_ok = dur > 0.5 and (not is_shorts or dur <= 180.0)
    checks.append(
        QACheckItem(
            check_name="duration_within_bounds",
            passed=dur_ok,
            severity="critical",
            detail=(
                f"Verified video duration is {dur:.2f}s."
                if dur_ok
                else f"Duration {dur:.2f}s is invalid or exceeds YouTube Shorts 180s bound."
            ),
        )
    )

    # 4. Script approval gate check
    story_ok = approved_story is not None
    checks.append(
        QACheckItem(
            check_name="story_accuracy_approved",
            passed=story_ok,
            severity="critical",
            detail=(
                f"Approved screenplay v{approved_story.version} verified."
                if approved_story
                else "Screenplay has not passed manual accuracy approval in Script Editor."
            ),
        )
    )

    # 5. Mythology source citations check
    citations_ok = len(sources) > 0
    checks.append(
        QACheckItem(
            check_name="scriptural_citations_recorded",
            passed=citations_ok,
            severity="warning",
            detail=(
                f"{len(sources)} classified mythology source(s) linked to project."
                if citations_ok
                else "No source citations found; add primary/traditional source attribution before public release."
            ),
        )
    )

    # 6. Audio narration & subtitle track checks for final renders
    is_final = video.video_type == GeneratedVideoType.FINAL_RENDER
    checks.append(
        QACheckItem(
            check_name="multilingual_narration_present",
            passed=narration is not None or not is_final,
            severity="warning",
            detail=(
                f"Voice narration ({video.language}) verified ({narration.voice_name})."
                if narration
                else f"No generated Narration record found for '{video.language}'."
            ),
        )
    )
    checks.append(
        QACheckItem(
            check_name="subtitle_track_present",
            passed=subtitle is not None or not is_final,
            severity="warning",
            detail=(
                f"Subtitle track ({video.language}.{subtitle.format}) present."
                if subtitle
                else f"No Subtitle track found for '{video.language}'."
            ),
        )
    )

    # 7. Optional Gemini AI editorial audit (explicit opt-in)
    editorial_audit_status = "not_requested"
    editorial_audit: dict[str, Any] | None = None
    if payload.include_ai_editorial_check:
        provider = quality_provider or GeminiQualityProvider(cfg)
        screenplay_text = fallback_story.screenplay_markdown if fallback_story else project.topic_query
        citations = [
            f"[{s.classification.value}] {s.source_title}: {s.citation_reference or s.excerpt_summary}"
            for s in sources
        ]
        sub_excerpt = subtitle.content[:1200] if subtitle and subtitle.content else None
        audit_result = await provider.evaluate_project(
            topic_query=project.topic_query,
            category=project.topic_category.value,
            screenplay_markdown=screenplay_text,
            source_citations=citations,
            subtitle_excerpt=sub_excerpt,
            video_format=project.video_format.value,
        )
        editorial_audit_status = "completed"
        editorial_audit = audit_result.model_dump()
        checks.append(
            QACheckItem(
                check_name="gemini_editorial_and_policy_audit",
                passed=audit_result.youtube_policy_safe
                and audit_result.scriptural_faithfulness_score >= 0.7,
                severity="warning",
                detail=audit_result.summary,
            )
        )
        cost = Decimal("0.0100")
        db.add(
            UsageRecord(
                user_id=project.owner_id,
                project_id=project.id,
                service_name="gemini_api",
                operation_type="quality_audit",
                model_id=cfg.gemini_story_model,
                units=Decimal("1.0000"),
                unit_label="audit",
                estimated_cost_usd=cost,
                metadata_json={"video_id": str(video.id), "language": video.language},
            )
        )
        project.estimated_cost_usd = project.estimated_cost_usd + cost

    passed_critical = all(item.passed for item in checks if item.severity == "critical")
    qa_status = QAStatus.PASSED if passed_critical else QAStatus.FLAGGED
    checked_at = datetime.now(timezone.utc)

    video.qa_status = qa_status
    video.qa_report = {
        "qa_status": qa_status.value,
        "passed_critical_checks": passed_critical,
        "checks": [item.model_dump() for item in checks],
        "editorial_audit_status": editorial_audit_status,
        "editorial_audit": editorial_audit,
        "checked_at": checked_at.isoformat(),
    }
    project.status = ProjectStatus.QA_REVIEW
    project.current_step = max(project.current_step, 13)

    db.commit()
    db.refresh(video)

    return QAReportResponse(
        video_id=video.id,
        project_id=project.id,
        qa_status=qa_status,
        passed_critical_checks=passed_critical,
        checks=checks,
        editorial_audit_status=editorial_audit_status,
        editorial_audit=editorial_audit,
        checked_at=checked_at,
    )


def review_video_approval(
    db: Session,
    project_id: UUID,
    video_id: UUID,
    current_user: User,
    payload: VideoApprovalRequest,
    *,
    gcs_service: GCSStorageService | None = None,
) -> GeneratedVideoResponse:
    """Step 14: User previews and approves (or returns for editing) the rendered video."""
    project = _authorize_project(db, project_id, current_user)
    gcs = gcs_service or GCSStorageService()
    video = db.scalar(
        select(GeneratedVideo).where(
            GeneratedVideo.id == video_id,
            GeneratedVideo.project_id == project.id,
        )
    )
    if video is None:
        raise VideoNotFoundError("Generated video not found for this project.")

    if payload.approved:
        if video.qa_status == QAStatus.FLAGGED and not payload.override_qa_warnings:
            raise VideoApprovalError(
                "Video failed critical Quality Agent checks. Fix flagged items or pass override_qa_warnings=true."
            )
        now = datetime.now(timezone.utc)
        video.user_approved = True
        video.approved_at = now
        report = dict(video.qa_report or {})
        report["approval_decision"] = {
            "approved": True,
            "reviewed_by": current_user.email,
            "notes": payload.reviewer_notes,
            "override_qa_warnings": payload.override_qa_warnings,
            "decided_at": now.isoformat(),
        }
        video.qa_report = report
        project.status = ProjectStatus.APPROVED
        project.current_step = max(project.current_step, 14)
    else:
        video.user_approved = False
        video.approved_at = None
        report = dict(video.qa_report or {})
        report["approval_decision"] = {
            "approved": False,
            "reviewed_by": current_user.email,
            "notes": payload.reviewer_notes,
            "decided_at": datetime.now(timezone.utc).isoformat(),
        }
        video.qa_report = report
        project.status = ProjectStatus.EDITING

    db.commit()
    db.refresh(video)
    signed = gcs.generate_signed_url(video.gcs_uri) if video.gcs_uri else None
    return GeneratedVideoResponse.model_validate(video).model_copy(
        update={"signed_video_url": signed}
    )
