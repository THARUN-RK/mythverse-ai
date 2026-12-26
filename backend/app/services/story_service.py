"""Story screenplay and source-classification persistence & LangGraph execution."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.agents.base import BaseResearchProvider, BaseStoryProvider
from app.agents.gemini_gateway import GeminiProviderError, GeminiResearchProvider, GeminiStoryProvider
from app.agents.langgraph_pipeline import build_story_research_graph
from app.core.config import Settings, get_settings
from app.models.enums import ProjectStatus, StoryApprovalStatus, UserRole
from app.models.project import Project
from app.models.story import Story, StorySource
from app.models.usage import UsageRecord
from app.models.user import User
from app.schemas.story import (
    ProjectStoriesResponse,
    StoryApprovalRequest,
    StoryCreateManualRequest,
    StoryGenerateRequest,
    StoryResponse,
    StorySourceCreate,
    StorySourceResponse,
    StoryUpdateRequest,
)
from app.services.project_service import ProjectAccessDeniedError, ProjectNotFoundError


class StoryNotFoundError(Exception):
    """Raised when a story record is missing."""


def _authorize_project(db: Session, project_id: UUID, current_user: User) -> Project:
    project = db.scalar(select(Project).where(Project.id == project_id))
    if project is None:
        raise ProjectNotFoundError("Project not found.")
    if project.owner_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise ProjectAccessDeniedError("You do not have permission to access this project.")
    return project


def _get_authorized_story(db: Session, story_id: UUID, current_user: User) -> Story:
    story = db.scalar(
        select(Story).options(selectinload(Story.sources)).where(Story.id == story_id)
    )
    if story is None:
        raise StoryNotFoundError("Story not found.")
    _authorize_project(db, story.project_id, current_user)
    return story


async def generate_story_with_agents(
    db: Session,
    current_user: User,
    payload: StoryGenerateRequest,
    *,
    research_provider: BaseResearchProvider | None = None,
    story_provider: BaseStoryProvider | None = None,
    settings: Settings | None = None,
) -> StoryResponse:
    """Execute LangGraph Research -> Story workflow and persist story + classified citations."""
    cfg = settings or get_settings()
    project = _authorize_project(db, payload.project_id, current_user)

    res_agent = research_provider or GeminiResearchProvider(cfg)
    story_agent = story_provider or GeminiStoryProvider(cfg)

    graph = build_story_research_graph(
        research_provider=res_agent,
        story_provider=story_agent,
    )

    director_notes = project.description or ""
    if payload.custom_instructions:
        director_notes = f"{director_notes}\n{payload.custom_instructions}".strip()

    state = await graph.ainvoke(
        {
            "project_id": str(project.id),
            "topic_category": project.topic_category.value,
            "topic_query": project.topic_query,
            "language": project.primary_language.value,
            "video_format": project.video_format.value,
            "target_duration_seconds": project.target_duration_seconds,
            "director_notes": director_notes or None,
            "use_web_grounding": payload.use_web_grounding,
        }
    )

    research = state["research_findings"]
    screenplay = state["screenplay"]

    max_version = (
        db.scalar(select(func.max(Story.version)).where(Story.project_id == project.id)) or 0
    )

    story = Story(
        project_id=project.id,
        version=max_version + 1,
        language=project.primary_language.value,
        title=screenplay.title,
        logline=screenplay.logline,
        screenplay_markdown=screenplay.screenplay_markdown,
        moral_takeaway=screenplay.moral_takeaway,
        accuracy_review_status=StoryApprovalStatus.PENDING_REVIEW,
        is_approved_for_video=False,
    )
    db.add(story)
    db.flush()

    for src in research.sources:
        db.add(
            StorySource(
                project_id=project.id,
                story_id=story.id,
                source_title=src.source_title,
                classification=src.classification,
                citation_reference=src.citation_reference,
                source_url=src.source_url,
                excerpt_summary=src.excerpt_summary,
                confidence_score=src.confidence_score,
            )
        )

    estimated_cost = Decimal("0.0200")
    db.add(
        UsageRecord(
            user_id=project.owner_id,
            project_id=project.id,
            service_name="gemini_api",
            operation_type="research_and_story",
            model_id=cfg.gemini_story_model,
            units=Decimal("1.0000"),
            unit_label="workflow_run",
            estimated_cost_usd=estimated_cost,
            metadata_json={"story_id": str(story.id), "sources_count": len(research.sources)},
        )
    )
    project.estimated_cost_usd = project.estimated_cost_usd + estimated_cost
    project.status = ProjectStatus.SCRIPTING
    project.current_step = max(project.current_step, 3)

    db.commit()
    refreshed = _get_authorized_story(db, story.id, current_user)
    return StoryResponse.model_validate(refreshed)


def create_manual_story(
    db: Session,
    current_user: User,
    payload: StoryCreateManualRequest,
) -> StoryResponse:
    """Persist an author-drafted screenplay and classified sources into PostgreSQL."""
    project = _authorize_project(db, payload.project_id, current_user)
    max_version = (
        db.scalar(select(func.max(Story.version)).where(Story.project_id == project.id)) or 0
    )

    story = Story(
        project_id=project.id,
        version=max_version + 1,
        language=payload.language,
        title=payload.title.strip(),
        logline=payload.logline.strip() if payload.logline else None,
        screenplay_markdown=payload.screenplay_markdown,
        moral_takeaway=payload.moral_takeaway.strip() if payload.moral_takeaway else None,
        accuracy_review_status=StoryApprovalStatus.PENDING_REVIEW,
        is_approved_for_video=False,
    )
    db.add(story)
    db.flush()

    for src in payload.sources:
        db.add(
            StorySource(
                project_id=project.id,
                story_id=story.id,
                source_title=src.source_title.strip(),
                classification=src.classification,
                citation_reference=src.citation_reference,
                source_url=src.source_url,
                excerpt_summary=src.excerpt_summary.strip(),
                confidence_score=src.confidence_score,
            )
        )

    project.status = ProjectStatus.SCRIPTING
    project.current_step = max(project.current_step, 3)
    db.commit()

    refreshed = _get_authorized_story(db, story.id, current_user)
    return StoryResponse.model_validate(refreshed)


def get_story_detail(db: Session, story_id: UUID, current_user: User) -> StoryResponse:
    story = _get_authorized_story(db, story_id, current_user)
    return StoryResponse.model_validate(story)


def list_project_stories(
    db: Session,
    project_id: UUID,
    current_user: User,
) -> ProjectStoriesResponse:
    project = _authorize_project(db, project_id, current_user)
    stories = list(
        db.scalars(
            select(Story)
            .options(selectinload(Story.sources))
            .where(Story.project_id == project.id)
            .order_by(Story.version.desc(), Story.created_at.desc())
        ).all()
    )
    sources = list(
        db.scalars(
            select(StorySource)
            .where(StorySource.project_id == project.id)
            .order_by(StorySource.created_at.desc())
        ).all()
    )
    return ProjectStoriesResponse(
        project_id=project.id,
        stories=[StoryResponse.model_validate(s) for s in stories],
        sources=[StorySourceResponse.model_validate(src) for src in sources],
    )


def update_story(
    db: Session,
    story_id: UUID,
    current_user: User,
    payload: StoryUpdateRequest,
) -> StoryResponse:
    story = _get_authorized_story(db, story_id, current_user)
    updates = payload.model_dump(exclude_unset=True)
    if "title" in updates and updates["title"] is not None:
        story.title = updates["title"].strip()
    if "logline" in updates:
        story.logline = updates["logline"].strip() if updates["logline"] else None
    if "screenplay_markdown" in updates and updates["screenplay_markdown"] is not None:
        story.screenplay_markdown = updates["screenplay_markdown"]
        # Editing script text requires fresh review approval before video generation.
        story.is_approved_for_video = False
        story.accuracy_review_status = StoryApprovalStatus.PENDING_REVIEW
        story.approved_at = None
    if "moral_takeaway" in updates:
        story.moral_takeaway = (
            updates["moral_takeaway"].strip() if updates["moral_takeaway"] else None
        )

    db.commit()
    refreshed = _get_authorized_story(db, story.id, current_user)
    return StoryResponse.model_validate(refreshed)


def approve_story(
    db: Session,
    story_id: UUID,
    current_user: User,
    payload: StoryApprovalRequest,
) -> StoryResponse:
    """Explicit user review gate required before downstream scene & video generation."""
    story = _get_authorized_story(db, story_id, current_user)
    if payload.approved:
        story.is_approved_for_video = True
        story.accuracy_review_status = StoryApprovalStatus.APPROVED
        story.approved_at = datetime.now(timezone.utc)
    else:
        story.is_approved_for_video = False
        story.accuracy_review_status = StoryApprovalStatus.NEEDS_REVISION
        story.approved_at = None

    db.commit()
    refreshed = _get_authorized_story(db, story.id, current_user)
    return StoryResponse.model_validate(refreshed)


def add_story_source(
    db: Session,
    story_id: UUID,
    current_user: User,
    payload: StorySourceCreate,
) -> StorySourceResponse:
    story = _get_authorized_story(db, story_id, current_user)
    source = StorySource(
        project_id=story.project_id,
        story_id=story.id,
        source_title=payload.source_title.strip(),
        classification=payload.classification,
        citation_reference=payload.citation_reference,
        source_url=payload.source_url,
        excerpt_summary=payload.excerpt_summary.strip(),
        confidence_score=payload.confidence_score,
    )
    db.add(source)
    db.commit()
    db.refresh(source)
    return StorySourceResponse.model_validate(source)
