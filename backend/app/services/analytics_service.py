"""Project-level production telemetry and YouTube analytics aggregation service."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.base import BaseYouTubePublisher
from app.core.config import Settings, get_settings
from app.core.security import TokenValidationError
from app.models.character import Character
from app.models.enums import (
    GeneratedVideoType,
    PublishingStatus,
    QAStatus,
    SupportedLanguage,
    UserRole,
    VideoJobStatus,
)
from app.models.media import Narration, Subtitle
from app.models.project import Project
from app.models.publishing import PublishingJob, YouTubeConnection
from app.models.scene import Scene
from app.models.story import Story, StorySource
from app.models.usage import UsageRecord
from app.models.user import User
from app.models.video import GeneratedVideo, VideoJob
from app.schemas.phase5 import (
    MultilingualCoverageMetrics,
    PipelineProgressMetrics,
    ProjectAnalyticsResponse,
    PublishingJobResponse,
    ServiceCostSummary,
    SourceClassificationCount,
    VideoJobAnalyticsMetrics,
    YouTubeAnalyticsSummary,
)
from app.services.project_service import ProjectAccessDeniedError, ProjectNotFoundError
from app.services.publishing_service import ensure_fresh_access_token
from app.services.youtube_service import GoogleYouTubePublisher, YouTubeAPIError


def _authorize_project(db: Session, project_id: UUID, current_user: User) -> Project:
    project = db.scalar(select(Project).where(Project.id == project_id))
    if project is None:
        raise ProjectNotFoundError("Project not found.")
    if project.owner_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise ProjectAccessDeniedError("You do not have permission to access this project.")
    return project


async def get_project_analytics(
    db: Session,
    project_id: UUID,
    current_user: User,
    *,
    sync_youtube: bool = False,
    publisher: BaseYouTubePublisher | None = None,
    settings: Settings | None = None,
) -> ProjectAnalyticsResponse:
    """Aggregate real PostgreSQL production metrics and optional YouTube Data API statistics."""
    cfg = settings or get_settings()
    project = _authorize_project(db, project_id, current_user)

    stories = list(db.scalars(select(Story).where(Story.project_id == project.id)).all())
    sources = list(db.scalars(select(StorySource).where(StorySource.project_id == project.id)).all())
    characters = list(db.scalars(select(Character).where(Character.project_id == project.id)).all())
    scenes = list(db.scalars(select(Scene).where(Scene.project_id == project.id)).all())
    jobs = list(db.scalars(select(VideoJob).where(VideoJob.project_id == project.id)).all())
    videos = list(
        db.scalars(select(GeneratedVideo).where(GeneratedVideo.project_id == project.id)).all()
    )
    narrations = list(db.scalars(select(Narration).where(Narration.project_id == project.id)).all())
    subtitles = list(db.scalars(select(Subtitle).where(Subtitle.project_id == project.id)).all())
    usage_rows = list(db.scalars(select(UsageRecord).where(UsageRecord.project_id == project.id)).all())
    pub_jobs = list(
        db.scalars(
            select(PublishingJob)
            .where(PublishingJob.project_id == project.id)
            .order_by(PublishingJob.created_at.desc())
        ).all()
    )

    approved_stories = sum(1 for s in stories if s.is_approved_for_video)
    completion_pct = min(100, round((project.current_step / 15) * 100))
    pipeline = PipelineProgressMetrics(
        current_step=project.current_step,
        total_steps=15,
        completion_percentage=completion_pct,
        project_status=project.status.value,
        stories_count=len(stories),
        approved_stories_count=approved_stories,
        sources_count=len(sources),
        characters_count=len(characters),
        scenes_count=len(scenes),
        total_scene_duration_seconds=sum(int(s.duration_seconds) for s in scenes),
    )

    source_counts: dict[str, int] = defaultdict(int)
    for src in sources:
        source_counts[src.classification.value] += 1
    source_breakdown = [
        SourceClassificationCount(classification=cls_name, count=count)
        for cls_name, count in sorted(source_counts.items())
    ]

    succeeded_jobs = sum(1 for j in jobs if j.generation_status == VideoJobStatus.SUCCEEDED)
    failed_jobs = sum(1 for j in jobs if j.generation_status == VideoJobStatus.FAILED)
    active_jobs = sum(
        1
        for j in jobs
        if j.generation_status
        in {
            VideoJobStatus.QUEUED,
            VideoJobStatus.DISPATCHED,
            VideoJobStatus.RUNNING,
            VideoJobStatus.POLLING,
        }
    )
    total_retries = sum(max(0, j.attempt_count - 1) for j in jobs)
    durations = [
        (j.completed_at - j.started_at).total_seconds()
        for j in jobs
        if j.completed_at is not None and j.started_at is not None
    ]
    avg_gen = round(sum(durations) / len(durations), 2) if durations else None
    success_rate = round((succeeded_jobs / len(jobs)) * 100.0, 1) if jobs else 0.0

    video_jobs_metrics = VideoJobAnalyticsMetrics(
        total_jobs=len(jobs),
        succeeded_jobs=succeeded_jobs,
        failed_jobs=failed_jobs,
        active_jobs=active_jobs,
        total_retries=total_retries,
        success_rate_percentage=success_rate,
        avg_generation_seconds=avg_gen,
    )

    multilingual = MultilingualCoverageMetrics(
        target_languages=[SupportedLanguage(lang) for lang in project.target_languages],
        story_languages=sorted({s.language for s in stories}),
        subtitle_languages=sorted({s.language for s in subtitles}),
        narration_languages=sorted({n.language for n in narrations}),
        render_languages=sorted(
            {v.language for v in videos if v.video_type == GeneratedVideoType.FINAL_RENDER}
        ),
    )

    qa_passed = sum(1 for v in videos if v.qa_status == QAStatus.PASSED)
    qa_flagged = sum(1 for v in videos if v.qa_status == QAStatus.FLAGGED)
    user_approved = sum(1 for v in videos if v.user_approved)

    cost_groups: dict[str, tuple[int, Decimal]] = defaultdict(lambda: (0, Decimal("0.0000")))
    for rec in usage_rows:
        cnt, total = cost_groups[rec.service_name]
        cost_groups[rec.service_name] = (cnt + 1, total + rec.estimated_cost_usd)
    cost_by_service = [
        ServiceCostSummary(service_name=svc, operation_count=cnt, total_cost_usd=total)
        for svc, (cnt, total) in sorted(cost_groups.items())
    ]

    # Live YouTube stats sync when requested & OAuth connection exists
    published_jobs = [
        j for j in pub_jobs if j.status == PublishingStatus.PUBLISHED and j.external_video_id
    ]
    live_sync_attempted = False
    live_sync_status = "no_published_videos"
    if published_jobs:
        if not sync_youtube:
            live_sync_status = "cached_postgresql"
        else:
            conn = db.scalar(
                select(YouTubeConnection).where(
                    YouTubeConnection.user_id == project.owner_id,
                    YouTubeConnection.is_active.is_(True),
                )
            )
            if conn is None:
                live_sync_status = "youtube_not_connected"
            else:
                live_sync_attempted = True
                yt = publisher or GoogleYouTubePublisher(cfg)
                try:
                    token = await ensure_fresh_access_token(db, conn, yt)
                    now = datetime.now(timezone.utc)
                    for pub_job in published_jobs:
                        if not pub_job.external_video_id:
                            continue
                        stats = await yt.fetch_video_statistics(
                            access_token=token,
                            video_id=pub_job.external_video_id,
                        )
                        pub_job.analytics_views = stats.views
                        pub_job.analytics_likes = stats.likes
                        pub_job.analytics_comments = stats.comments
                        pub_job.analytics_synced_at = now
                    db.commit()
                    for pub_job in published_jobs:
                        db.refresh(pub_job)
                    live_sync_status = "synced"
                except (YouTubeAPIError, TokenValidationError) as exc:
                    message = exc.message if isinstance(exc, YouTubeAPIError) else str(exc)
                    live_sync_status = f"sync_failed: {message}"

    yt_summary = YouTubeAnalyticsSummary(
        published_videos_count=len(published_jobs),
        total_views=sum(j.analytics_views for j in published_jobs),
        total_likes=sum(j.analytics_likes for j in published_jobs),
        total_comments=sum(j.analytics_comments for j in published_jobs),
        live_sync_attempted=live_sync_attempted,
        live_sync_status=live_sync_status,
        videos=[PublishingJobResponse.model_validate(j) for j in pub_jobs],
    )

    return ProjectAnalyticsResponse(
        project_id=project.id,
        project_title=project.title,
        topic_category=project.topic_category.value,
        video_format=project.video_format.value,
        estimated_cost_usd=project.estimated_cost_usd,
        cost_limit_usd=project.cost_limit_usd,
        pipeline=pipeline,
        source_breakdown=source_breakdown,
        video_jobs=video_jobs_metrics,
        multilingual=multilingual,
        qa_passed_videos=qa_passed,
        qa_flagged_videos=qa_flagged,
        user_approved_videos=user_approved,
        cost_by_service=cost_by_service,
        youtube=yt_summary,
    )
