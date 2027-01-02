"""Scene breakdown, character library, and reference image service."""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.agents.base import (
    BaseCharacterProvider,
    BaseImageProvider,
    BaseSceneBreakdownProvider,
)
from app.agents.gemini_gateway import (
    GeminiCharacterProvider,
    GeminiImageProvider,
    GeminiSceneBreakdownProvider,
)
from app.agents.langgraph_pipeline import build_scene_character_graph
from app.core.config import Settings, get_settings
from app.models.character import Character, CharacterReference
from app.models.enums import ProjectStatus, UserRole
from app.models.project import Project
from app.models.scene import Scene
from app.models.story import Story
from app.models.usage import UsageRecord
from app.models.user import User
from app.schemas.story import (
    CharacterCreateRequest,
    CharacterListResponse,
    CharacterReferenceResponse,
    CharacterResponse,
    SceneAndCharacterGenerationResponse,
    SceneGenerateRequest,
    SceneListResponse,
    SceneResponse,
    SceneUpdateRequest,
)
from app.services.gcs_service import GCSStorageService
from app.services.project_service import ProjectAccessDeniedError, ProjectNotFoundError
from app.services.story_service import StoryNotFoundError


class StoryApprovalRequiredError(Exception):
    """Raised when attempting scene generation on an unapproved screenplay."""


class SceneNotFoundError(Exception):
    """Raised when a scene ID does not exist."""


class CharacterNotFoundError(Exception):
    """Raised when a character ID does not exist."""


def _authorize_project(db: Session, project_id: UUID, current_user: User) -> Project:
    project = db.scalar(select(Project).where(Project.id == project_id))
    if project is None:
        raise ProjectNotFoundError("Project not found.")
    if project.owner_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise ProjectAccessDeniedError("You do not have permission to access this project.")
    return project


def _scene_to_response(scene: Scene, gcs: GCSStorageService) -> SceneResponse:
    signed = (
        gcs.generate_signed_url(scene.reference_image_gcs_uri)
        if scene.reference_image_gcs_uri
        else None
    )
    return SceneResponse.model_validate(scene).model_copy(
        update={"signed_reference_image_url": signed}
    )


def _character_to_response(char: Character, gcs: GCSStorageService) -> CharacterResponse:
    refs = [
        CharacterReferenceResponse.model_validate(ref).model_copy(
            update={"signed_url": gcs.generate_signed_url(ref.gcs_uri)}
        )
        for ref in char.references
    ]
    return CharacterResponse.model_validate(char).model_copy(update={"references": refs})


async def generate_scenes_and_characters(
    db: Session,
    current_user: User,
    payload: SceneGenerateRequest,
    *,
    character_provider: BaseCharacterProvider | None = None,
    scene_provider: BaseSceneBreakdownProvider | None = None,
    gcs_service: GCSStorageService | None = None,
    settings: Settings | None = None,
) -> SceneAndCharacterGenerationResponse:
    """Run LangGraph Character -> Scene workflow from an approved screenplay."""
    cfg = settings or get_settings()
    gcs = gcs_service or GCSStorageService(cfg)
    project = _authorize_project(db, payload.project_id, current_user)

    if payload.story_id:
        story = db.scalar(
            select(Story).where(Story.id == payload.story_id, Story.project_id == project.id)
        )
    else:
        story = db.scalar(
            select(Story)
            .where(Story.project_id == project.id)
            .order_by(Story.is_approved_for_video.desc(), Story.version.desc())
        )

    if story is None:
        raise StoryNotFoundError(
            "No story exists for this project. Generate or write a screenplay first."
        )

    if payload.require_approved_story and not story.is_approved_for_video:
        raise StoryApprovalRequiredError(
            "Story script must be reviewed and approved before generating scenes and visual prompts."
        )

    char_agent = character_provider or GeminiCharacterProvider(cfg)
    scene_agent = scene_provider or GeminiSceneBreakdownProvider(cfg)
    graph = build_scene_character_graph(
        character_provider=char_agent,
        scene_provider=scene_agent,
    )

    state = await graph.ainvoke(
        {
            "project_id": str(project.id),
            "topic_category": project.topic_category.value,
            "screenplay_markdown": story.screenplay_markdown,
            "video_format": project.video_format.value,
            "target_duration_seconds": project.target_duration_seconds,
        }
    )

    chars_result = state["characters_result"]
    scenes_result = state["scenes_result"]

    # Upsert characters by name within project to avoid duplicates across runs
    existing_chars = {
        c.name.lower(): c
        for c in db.scalars(select(Character).where(Character.project_id == project.id)).all()
    }
    saved_chars: list[Character] = []
    for c in chars_result.characters:
        key = c.name.strip().lower()
        if key in existing_chars:
            char_row = existing_chars[key]
            char_row.role_in_story = c.role_in_story
            char_row.canonical_description = c.canonical_description
            char_row.visual_style_prompt = c.visual_style_prompt
            char_row.attire_and_iconography = c.attire_and_iconography
            char_row.voice_profile = c.voice_profile
        else:
            char_row = Character(
                project_id=project.id,
                name=c.name.strip(),
                role_in_story=c.role_in_story,
                canonical_description=c.canonical_description,
                visual_style_prompt=c.visual_style_prompt,
                attire_and_iconography=c.attire_and_iconography,
                voice_profile=c.voice_profile,
            )
            db.add(char_row)
            existing_chars[key] = char_row
        saved_chars.append(char_row)

    # Clear previous scenes tied to this story before writing fresh breakdown
    old_scenes = list(
        db.scalars(
            select(Scene).where(Scene.project_id == project.id, Scene.story_id == story.id)
        ).all()
    )
    for old_s in old_scenes:
        db.delete(old_s)
    db.flush()

    saved_scenes: list[Scene] = []
    for beat in sorted(scenes_result.scenes, key=lambda x: x.scene_number):
        scene_row = Scene(
            project_id=project.id,
            story_id=story.id,
            scene_number=beat.scene_number,
            title=beat.title.strip(),
            setting_description=beat.setting_description,
            narration_text=beat.narration_text,
            visual_prompt=beat.visual_prompt,
            camera_direction=beat.camera_direction,
            duration_seconds=beat.duration_seconds,
        )
        db.add(scene_row)
        saved_scenes.append(scene_row)

    estimated_cost = Decimal("0.0150")
    db.add(
        UsageRecord(
            user_id=project.owner_id,
            project_id=project.id,
            service_name="gemini_api",
            operation_type="character_and_scene_breakdown",
            model_id=cfg.gemini_story_model,
            units=Decimal("1.0000"),
            unit_label="workflow_run",
            estimated_cost_usd=estimated_cost,
            metadata_json={"story_id": str(story.id), "scenes_count": len(saved_scenes)},
        )
    )
    project.estimated_cost_usd = project.estimated_cost_usd + estimated_cost
    project.status = ProjectStatus.VISUAL_PREP
    project.current_step = max(project.current_step, 6)

    db.commit()

    refreshed_chars = list(
        db.scalars(
            select(Character)
            .options(selectinload(Character.references))
            .where(Character.project_id == project.id)
            .order_by(Character.created_at.asc())
        ).all()
    )
    refreshed_scenes = list(
        db.scalars(
            select(Scene)
            .where(Scene.project_id == project.id)
            .order_by(Scene.scene_number.asc())
        ).all()
    )

    return SceneAndCharacterGenerationResponse(
        project_id=project.id,
        story_id=story.id,
        characters=[_character_to_response(c, gcs) for c in refreshed_chars],
        scenes=[_scene_to_response(s, gcs) for s in refreshed_scenes],
    )


def list_project_scenes(
    db: Session,
    project_id: UUID,
    current_user: User,
    *,
    gcs_service: GCSStorageService | None = None,
) -> SceneListResponse:
    project = _authorize_project(db, project_id, current_user)
    gcs = gcs_service or GCSStorageService()
    scenes = list(
        db.scalars(
            select(Scene)
            .where(Scene.project_id == project.id)
            .order_by(Scene.scene_number.asc())
        ).all()
    )
    return SceneListResponse(
        project_id=project.id,
        scenes=[_scene_to_response(s, gcs) for s in scenes],
    )


def update_scene(
    db: Session,
    scene_id: UUID,
    current_user: User,
    payload: SceneUpdateRequest,
    *,
    gcs_service: GCSStorageService | None = None,
) -> SceneResponse:
    scene = db.scalar(select(Scene).where(Scene.id == scene_id))
    if scene is None:
        raise SceneNotFoundError("Scene not found.")
    _authorize_project(db, scene.project_id, current_user)
    gcs = gcs_service or GCSStorageService()

    updates = payload.model_dump(exclude_unset=True)
    for field_name, val in updates.items():
        if val is not None:
            setattr(scene, field_name, val.strip() if isinstance(val, str) else val)

    db.commit()
    db.refresh(scene)
    return _scene_to_response(scene, gcs)


async def generate_scene_reference_image(
    db: Session,
    scene_id: UUID,
    current_user: User,
    *,
    image_provider: BaseImageProvider | None = None,
    gcs_service: GCSStorageService | None = None,
    settings: Settings | None = None,
) -> SceneResponse:
    """Step 7 Image Agent: generate a scene reference frame and store in private GCS."""
    cfg = settings or get_settings()
    gcs = gcs_service or GCSStorageService(cfg)
    provider = image_provider or GeminiImageProvider(cfg)

    scene = db.scalar(select(Scene).where(Scene.id == scene_id))
    if scene is None:
        raise SceneNotFoundError("Scene not found.")
    project = _authorize_project(db, scene.project_id, current_user)

    img_bytes, mime_type = await provider.generate_reference_image(
        prompt=f"{scene.setting_description}. {scene.visual_prompt}",
        aspect_ratio=project.video_format.value,
    )
    ext = "png" if "png" in mime_type else "jpg"
    gcs_uri = gcs.upload_or_store_bytes(
        object_path=f"projects/{project.id}/scene-references/{scene.id}.{ext}",
        data=img_bytes,
        content_type=mime_type,
    )
    scene.reference_image_gcs_uri = gcs_uri
    project.current_step = max(project.current_step, 7)

    estimated_cost = Decimal("0.0400")
    db.add(
        UsageRecord(
            user_id=project.owner_id,
            project_id=project.id,
            service_name="gemini_image",
            operation_type="scene_reference_image",
            model_id=cfg.gemini_image_model,
            units=Decimal("1.0000"),
            unit_label="image",
            estimated_cost_usd=estimated_cost,
            metadata_json={"scene_id": str(scene.id), "gcs_uri": gcs_uri},
        )
    )
    project.estimated_cost_usd = project.estimated_cost_usd + estimated_cost
    db.commit()
    db.refresh(scene)
    return _scene_to_response(scene, gcs)


def list_project_characters(
    db: Session,
    project_id: UUID,
    current_user: User,
    *,
    gcs_service: GCSStorageService | None = None,
) -> CharacterListResponse:
    project = _authorize_project(db, project_id, current_user)
    gcs = gcs_service or GCSStorageService()
    chars = list(
        db.scalars(
            select(Character)
            .options(selectinload(Character.references))
            .where(Character.project_id == project.id)
            .order_by(Character.created_at.asc())
        ).all()
    )
    return CharacterListResponse(
        project_id=project.id,
        characters=[_character_to_response(c, gcs) for c in chars],
    )


def create_character(
    db: Session,
    current_user: User,
    payload: CharacterCreateRequest,
    *,
    gcs_service: GCSStorageService | None = None,
) -> CharacterResponse:
    project = _authorize_project(db, payload.project_id, current_user)
    gcs = gcs_service or GCSStorageService()
    char = Character(
        project_id=project.id,
        name=payload.name.strip(),
        role_in_story=payload.role_in_story,
        canonical_description=payload.canonical_description.strip(),
        visual_style_prompt=payload.visual_style_prompt.strip(),
        attire_and_iconography=payload.attire_and_iconography,
        voice_profile=payload.voice_profile,
    )
    db.add(char)
    db.commit()
    refreshed = db.scalar(
        select(Character).options(selectinload(Character.references)).where(Character.id == char.id)
    )
    assert refreshed is not None
    return _character_to_response(refreshed, gcs)


async def generate_character_reference_image(
    db: Session,
    character_id: UUID,
    current_user: User,
    *,
    image_provider: BaseImageProvider | None = None,
    gcs_service: GCSStorageService | None = None,
    settings: Settings | None = None,
) -> CharacterResponse:
    """Generate a character portrait visual reference and store in private GCS."""
    cfg = settings or get_settings()
    gcs = gcs_service or GCSStorageService(cfg)
    provider = image_provider or GeminiImageProvider(cfg)

    char = db.scalar(
        select(Character)
        .options(selectinload(Character.references))
        .where(Character.id == character_id)
    )
    if char is None:
        raise CharacterNotFoundError("Character not found.")
    project = _authorize_project(db, char.project_id, current_user)

    prompt = (
        f"Classical Indian mythology character portrait of {char.name}. "
        f"{char.canonical_description} {char.visual_style_prompt} "
        f"Attire & Iconography: {char.attire_and_iconography or 'Traditional epic attire'}."
    )
    img_bytes, mime_type = await provider.generate_reference_image(
        prompt=prompt,
        aspect_ratio="16:9",
    )
    ext = "png" if "png" in mime_type else "jpg"
    ref_id = uuid4()
    gcs_uri = gcs.upload_or_store_bytes(
        object_path=f"projects/{project.id}/character-references/{char.id}/{ref_id}.{ext}",
        data=img_bytes,
        content_type=mime_type,
    )
    db.add(
        CharacterReference(
            id=ref_id,
            character_id=char.id,
            reference_type="portrait",
            prompt_used=prompt,
            gcs_uri=gcs_uri,
        )
    )
    project.current_step = max(project.current_step, 7)

    estimated_cost = Decimal("0.0400")
    db.add(
        UsageRecord(
            user_id=project.owner_id,
            project_id=project.id,
            service_name="gemini_image",
            operation_type="character_reference_image",
            model_id=cfg.gemini_image_model,
            units=Decimal("1.0000"),
            unit_label="image",
            estimated_cost_usd=estimated_cost,
            metadata_json={"character_id": str(char.id), "reference_id": str(ref_id), "gcs_uri": gcs_uri},
        )
    )
    project.estimated_cost_usd = project.estimated_cost_usd + estimated_cost
    db.commit()

    refreshed = db.scalar(
        select(Character).options(selectinload(Character.references)).where(Character.id == char.id)
    )
    assert refreshed is not None
    return _character_to_response(refreshed, gcs)
