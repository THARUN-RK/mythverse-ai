"""Mythology project CRUD, ownership verification, and real database summaries."""

from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.character import Character
from app.models.enums import ProjectStatus, UserRole
from app.models.media import Narration, Subtitle
from app.models.project import Project
from app.models.publishing import PublishingJob
from app.models.scene import Scene
from app.models.story import Story, StorySource
from app.models.user import User
from app.models.video import GeneratedVideo, VideoJob
from app.schemas.project import (
    DashboardSummary,
    ProjectCounts,
    ProjectCreate,
    ProjectDetailResponse,
    ProjectListResponse,
    ProjectResponse,
    ProjectUpdate,
)


class ProjectNotFoundError(Exception):
    """Raised when a project ID does not exist."""


class ProjectAccessDeniedError(Exception):
    """Raised when a user accesses a project they do not own."""


def create_project(db: Session, owner: User, payload: ProjectCreate) -> ProjectResponse:
    """Persist a new mythology video project in PostgreSQL (Workflow Step 1)."""
    project = Project(
        owner_id=owner.id,
        title=payload.title.strip(),
        topic_category=payload.topic_category,
        topic_query=payload.topic_query.strip(),
        description=payload.description.strip() if payload.description else None,
        primary_language=payload.primary_language,
        target_languages=[lang.value for lang in payload.target_languages],
        video_format=payload.video_format,
        target_duration_seconds=payload.target_duration_seconds,
        status=ProjectStatus.DRAFT,
        current_step=1,
        cost_limit_usd=payload.cost_limit_usd,
        estimated_cost_usd=Decimal("0.0000"),
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return ProjectResponse.model_validate(project)


def list_projects_for_user(
    db: Session,
    current_user: User,
    include_all: bool = False,
) -> ProjectListResponse:
    """List projects scoped to the user (or all for admins) with real DB aggregates."""
    stmt = select(Project).order_by(Project.created_at.desc())
    if not (include_all and current_user.role == UserRole.ADMIN):
        stmt = stmt.where(Project.owner_id == current_user.id)

    projects = list(db.scalars(stmt).all())
    project_ids = [project.id for project in projects]

    total_video_jobs = 0
    if project_ids:
        total_video_jobs = (
            db.scalar(
                select(func.count(VideoJob.id)).where(VideoJob.project_id.in_(project_ids))
            )
            or 0
        )

    active_statuses = {
        ProjectStatus.RESEARCHING,
        ProjectStatus.SCRIPTING,
        ProjectStatus.VISUAL_PREP,
        ProjectStatus.GENERATING_VIDEO,
        ProjectStatus.EDITING,
        ProjectStatus.QA_REVIEW,
    }
    active_projects = sum(1 for p in projects if p.status in active_statuses)
    total_cost = sum((p.estimated_cost_usd for p in projects), Decimal("0.0000"))

    return ProjectListResponse(
        summary=DashboardSummary(
            total_projects=len(projects),
            active_projects=active_projects,
            total_video_jobs=total_video_jobs,
            total_estimated_cost_usd=total_cost,
        ),
        projects=[ProjectResponse.model_validate(p) for p in projects],
    )


def _get_authorized_project(db: Session, project_id: UUID, current_user: User) -> Project:
    project = db.scalar(select(Project).where(Project.id == project_id))
    if project is None:
        raise ProjectNotFoundError("Project not found.")
    if project.owner_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise ProjectAccessDeniedError("You do not have permission to access this project.")
    return project


def get_project_detail(
    db: Session,
    project_id: UUID,
    current_user: User,
) -> ProjectDetailResponse:
    """Return full project details with real table row counts for each pipeline stage."""
    project = _get_authorized_project(db, project_id, current_user)

    counts = ProjectCounts(
        stories=db.scalar(select(func.count(Story.id)).where(Story.project_id == project.id)) or 0,
        story_sources=db.scalar(
            select(func.count(StorySource.id)).where(StorySource.project_id == project.id)
        )
        or 0,
        scenes=db.scalar(select(func.count(Scene.id)).where(Scene.project_id == project.id)) or 0,
        characters=db.scalar(
            select(func.count(Character.id)).where(Character.project_id == project.id)
        )
        or 0,
        video_jobs=db.scalar(
            select(func.count(VideoJob.id)).where(VideoJob.project_id == project.id)
        )
        or 0,
        generated_videos=db.scalar(
            select(func.count(GeneratedVideo.id)).where(GeneratedVideo.project_id == project.id)
        )
        or 0,
        narrations=db.scalar(
            select(func.count(Narration.id)).where(Narration.project_id == project.id)
        )
        or 0,
        subtitles=db.scalar(
            select(func.count(Subtitle.id)).where(Subtitle.project_id == project.id)
        )
        or 0,
        publishing_jobs=db.scalar(
            select(func.count(PublishingJob.id)).where(PublishingJob.project_id == project.id)
        )
        or 0,
    )

    base = ProjectResponse.model_validate(project)
    return ProjectDetailResponse(**base.model_dump(), counts=counts)


def update_project(
    db: Session,
    project_id: UUID,
    current_user: User,
    payload: ProjectUpdate,
) -> ProjectResponse:
    """Update editable fields of an owned project."""
    project = _get_authorized_project(db, project_id, current_user)
    updates = payload.model_dump(exclude_unset=True)

    if "title" in updates and updates["title"] is not None:
        project.title = updates["title"].strip()
    if "topic_query" in updates and updates["topic_query"] is not None:
        project.topic_query = updates["topic_query"].strip()
    if "description" in updates:
        project.description = updates["description"].strip() if updates["description"] else None
    if "target_languages" in updates and updates["target_languages"] is not None:
        langs = [lang.value for lang in updates["target_languages"]]
        if project.primary_language.value not in langs:
            langs.insert(0, project.primary_language.value)
        project.target_languages = list(dict.fromkeys(langs))
    if "target_duration_seconds" in updates and updates["target_duration_seconds"] is not None:
        project.target_duration_seconds = updates["target_duration_seconds"]
    if "cost_limit_usd" in updates and updates["cost_limit_usd"] is not None:
        project.cost_limit_usd = updates["cost_limit_usd"]

    db.add(project)
    db.commit()
    db.refresh(project)
    return ProjectResponse.model_validate(project)


def delete_project(db: Session, project_id: UUID, current_user: User) -> None:
    """Delete an owned project and cascade all related records."""
    project = _get_authorized_project(db, project_id, current_user)
    db.delete(project)
    db.commit()
