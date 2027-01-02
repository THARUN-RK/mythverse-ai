"""Automated tests for Phase 3 LangGraph agents, mythology source citations, approval gate, and scenes/characters."""

from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.agents.base import (
    BaseCharacterProvider,
    BaseImageProvider,
    BaseResearchProvider,
    BaseSceneBreakdownProvider,
    BaseStoryProvider,
    GeneratedCharacterProfile,
    GeneratedCharactersResult,
    GeneratedSceneBeat,
    GeneratedScenesResult,
    GeneratedScreenplay,
    ResearchFindings,
    StructuredSourceCitation,
)
from app.core.config import Settings
from app.models.enums import SourceClassification, StoryApprovalStatus
from app.models.user import User
from app.schemas.story import SceneGenerateRequest, StoryGenerateRequest
from app.services.scene_character_service import (
    StoryApprovalRequiredError,
    generate_character_reference_image,
    generate_scene_reference_image,
    generate_scenes_and_characters,
)
from app.services.story_service import generate_story_with_agents
from tests.test_video_jobs import MockGCSService


class MockResearchAgent(BaseResearchProvider):
    async def research_topic(self, *, topic_query: str, category: str, use_web_grounding: bool = True) -> ResearchFindings:
        return ResearchFindings(
            topic_summary=f"Researched {category}: {topic_query}",
            historical_context="Classical Sanskrit epic transmission and regional traditions.",
            scriptural_facts=["Vyasa Mahabharata Adi Parva accounts the primary vow."],
            regional_or_traditional_variations=["Southern folk retellings emphasize river symbolism."],
            creative_dramatic_notes=["Bridge transition narration with dawn temple atmosphere."],
            sources=[
                StructuredSourceCitation(
                    source_title="Mahabharata (BORI Critical Edition)",
                    classification=SourceClassification.PRIMARY_SCRIPTURE,
                    citation_reference="Adi Parva, Sambhava Parva",
                    excerpt_summary="Core scriptural account of Bhishma's vow.",
                    confidence_score=0.96,
                ),
                StructuredSourceCitation(
                    source_title="Regional Folk Tradition",
                    classification=SourceClassification.REGIONAL_RETELLING,
                    citation_reference="Oral Karnataka ballad tradition",
                    excerpt_summary="Added dramatic river dialogue for storytelling cadence.",
                    confidence_score=0.78,
                ),
            ],
        )


class MockStoryAgent(BaseStoryProvider):
    async def write_screenplay(self, **kwargs) -> GeneratedScreenplay:
        return GeneratedScreenplay(
            title="The Unbreakable Vow of Devavrata",
            logline="A prince renounces throne and lineage to honor his father's peace.",
            screenplay_markdown=(
                "## Scene 1: Banks of the Ganga\n"
                "NARRATOR: Beside the silver current, Devavrata speaks a vow that shakes the heavens.\n\n"
                "## Scene 2: The Sacred Oath\n"
                "NARRATOR: From that hour, the world names him Bhishma — he of the terrible oath."
            ),
            moral_takeaway="True dharma values integrity above inherited power.",
        )


class MockCharacterAgent(BaseCharacterProvider):
    async def extract_characters(self, *, screenplay_markdown: str, category: str) -> GeneratedCharactersResult:
        return GeneratedCharactersResult(
            characters=[
                GeneratedCharacterProfile(
                    name="Bhishma (Devavrata)",
                    role_in_story="Protagonist",
                    canonical_description="Noble Kuru prince known for unwavering filial duty.",
                    visual_style_prompt="Dignified epic warrior prince in white silk dhoti and gold armlets",
                    attire_and_iconography="White upper garment, royal crown, bow slung across shoulder",
                    voice_profile="Deep, measured baritone",
                )
            ]
        )


class MockSceneAgent(BaseSceneBreakdownProvider):
    async def breakdown_scenes(self, **kwargs) -> GeneratedScenesResult:
        return GeneratedScenesResult(
            scenes=[
                GeneratedSceneBeat(
                    scene_number=1,
                    title="Banks of the Ganga",
                    setting_description="Twilight riverside ghat with misty mountains and stone steps.",
                    narration_text="Beside the silver current, Devavrata speaks a vow.",
                    visual_prompt="Wide cinematic shot of royal prince standing beside sacred river at dusk",
                    camera_direction="Slow dolly push-in",
                    duration_seconds=6,
                ),
                GeneratedSceneBeat(
                    scene_number=2,
                    title="The Sacred Oath",
                    setting_description="Ancient sandstone courtyard illuminated by warm oil torches.",
                    narration_text="From that hour, the world names him Bhishma.",
                    visual_prompt="Heroic medium portrait in golden torchlight, dignified posture",
                    camera_direction="Low-angle upward tilt",
                    duration_seconds=6,
                ),
            ]
        )


class MockImageAgent(BaseImageProvider):
    async def generate_reference_image(self, *, prompt: str, aspect_ratio: str) -> tuple[bytes, str]:
        return b"mock-png-bytes", "image/png"


def _setup_user_and_project(client: TestClient, db_session: Session):
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "agent_tester@mythverse.ai",
            "full_name": "Agent Tester",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    user = db_session.get(User, UUID(reg.json()["user"]["id"]))
    assert user is not None

    proj = client.post(
        "/api/projects",
        headers=headers,
        json={
            "title": "Devavrata's Oath",
            "topic_category": "mahabharata",
            "topic_query": "Explore Bhishma's vow in Adi Parva and distinguish scripture from folk additions.",
            "primary_language": "en",
            "target_languages": ["en", "hi", "kn"],
            "video_format": "youtube_shorts_9_16",
            "target_duration_seconds": 60,
        },
    )
    assert proj.status_code == 201
    return headers, user, UUID(proj.json()["id"])


def test_generate_story_returns_503_without_gemini_key(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
):
    from app.core.config import get_settings

    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    try:
        headers, _, project_id = _setup_user_and_project(client, db_session)
        res = client.post(
            "/api/stories/generate",
            headers=headers,
            json={"project_id": str(project_id)},
        )
        assert res.status_code == 503
        assert "GEMINI_API_KEY" in res.json()["detail"]
    finally:
        get_settings.cache_clear()


@pytest.mark.anyio
async def test_langgraph_story_approval_gate_scenes_characters_and_images(
    client: TestClient, db_session: Session
):
    headers, user, project_id = _setup_user_and_project(client, db_session)
    cfg = Settings(gemini_api_key="test-key", gcp_project_id="test-proj", gcs_media_bucket="mythverse-test-bucket")

    # 1. Run LangGraph Research -> Story workflow
    story = await generate_story_with_agents(
        db_session,
        user,
        StoryGenerateRequest(project_id=project_id),
        research_provider=MockResearchAgent(),
        story_provider=MockStoryAgent(),
        settings=cfg,
    )
    assert story.version == 1
    assert story.is_approved_for_video is False
    assert story.accuracy_review_status == StoryApprovalStatus.PENDING_REVIEW
    assert len(story.sources) == 2
    assert {s.classification for s in story.sources} == {
        SourceClassification.PRIMARY_SCRIPTURE,
        SourceClassification.REGIONAL_RETELLING,
    }

    # 2. Scene breakdown MUST fail while story is unapproved (Section 9 Review Gate)
    with pytest.raises(StoryApprovalRequiredError):
        await generate_scenes_and_characters(
            db_session,
            user,
            SceneGenerateRequest(project_id=project_id, story_id=story.id),
            character_provider=MockCharacterAgent(),
            scene_provider=MockSceneAgent(),
            settings=cfg,
        )

    # 3. User approves screenplay via API endpoint
    approve_res = client.post(
        f"/api/stories/{story.id}/approve",
        headers=headers,
        json={"approved": True},
    )
    assert approve_res.status_code == 200
    assert approve_res.json()["is_approved_for_video"] is True

    # 4. Run LangGraph Character -> Scene workflow
    gcs = MockGCSService()
    sc_res = await generate_scenes_and_characters(
        db_session,
        user,
        SceneGenerateRequest(project_id=project_id, story_id=story.id),
        character_provider=MockCharacterAgent(),
        scene_provider=MockSceneAgent(),
        gcs_service=gcs,
        settings=cfg,
    )
    assert len(sc_res.characters) == 1
    assert sc_res.characters[0].name == "Bhishma (Devavrata)"
    assert len(sc_res.scenes) == 2
    assert sc_res.scenes[0].scene_number == 1

    # 5. Step 7 Image Agent creates reference images for scene and character
    scene_with_img = await generate_scene_reference_image(
        db_session,
        sc_res.scenes[0].id,
        user,
        image_provider=MockImageAgent(),
        gcs_service=gcs,
        settings=cfg,
    )
    assert scene_with_img.reference_image_gcs_uri is not None
    assert scene_with_img.signed_reference_image_url is not None

    char_with_img = await generate_character_reference_image(
        db_session,
        sc_res.characters[0].id,
        user,
        image_provider=MockImageAgent(),
        gcs_service=gcs,
        settings=cfg,
    )
    assert len(char_with_img.references) == 1
    char_with_img2 = await generate_character_reference_image(
        db_session,
        sc_res.characters[0].id,
        user,
        image_provider=MockImageAgent(),
        gcs_service=gcs,
        settings=cfg,
    )
    assert len(char_with_img2.references) == 2
    ref_uris = {ref.gcs_uri for ref in char_with_img2.references}
    assert len(ref_uris) == 2
    cost_res = client.get("/api/cost", headers=headers)
    assert cost_res.status_code == 200
    char_img_records = [
        r for r in cost_res.json()["records"] if r["operation_type"] == "character_reference_image"
    ]
    assert len(char_img_records) == 2

    # 6. Verify editing screenplay resets approval gate cleanly
    patch_res = client.patch(
        f"/api/stories/{story.id}",
        headers=headers,
        json={"screenplay_markdown": "## Revised Scene 1\nUpdated narration for accuracy."},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["is_approved_for_video"] is False
    assert patch_res.json()["accuracy_review_status"] == "pending_review"


def test_manual_story_creation_and_scene_listing_routes(client: TestClient, db_session: Session):
    headers, _, project_id = _setup_user_and_project(client, db_session)
    create_res = client.post(
        "/api/stories",
        headers=headers,
        json={
            "project_id": str(project_id),
            "title": "Curated Ramayana Opening",
            "logline": "Valmiki's opening dialogue with Narada.",
            "screenplay_markdown": "## Scene 1\nSage Valmiki asks Narada who embodies ideal dharma on earth.",
            "moral_takeaway": "Righteousness endures beyond adversity.",
            "language": "en",
            "sources": [
                {
                    "source_title": "Valmiki Ramayana",
                    "classification": "primary_scripture",
                    "citation_reference": "Bala Kanda, Sarga 1",
                    "excerpt_summary": "Opening dialogue between Valmiki and Narada.",
                }
            ],
        },
    )
    assert create_res.status_code == 201
    story_id = create_res.json()["id"]

    # Fetch story list and detail
    list_res = client.get(f"/api/stories/project/{project_id}", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()["stories"]) == 1
    assert len(list_res.json()["sources"]) == 1

    get_res = client.get(f"/api/stories/{story_id}", headers=headers)
    assert get_res.status_code == 200

    # Scenes endpoint returns 409 before approval
    scene_blocked = client.post(
        "/api/scenes/generate",
        headers=headers,
        json={"project_id": str(project_id), "story_id": story_id},
    )
    assert scene_blocked.status_code == 409


@pytest.mark.anyio
async def test_gemini_image_provider_uses_valid_model_and_response_format(monkeypatch):
    import base64
    from types import SimpleNamespace

    from app.agents import gemini_gateway
    from app.agents.gemini_gateway import GeminiImageProvider

    captured: dict = {}

    class FakeInteractions:
        def create(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(
                output_image=SimpleNamespace(
                    data=base64.b64encode(b"fake-img").decode("ascii"),
                    mime_type="image/png",
                )
            )

    class FakeClient:
        interactions = FakeInteractions()

    monkeypatch.setattr(gemini_gateway, "_build_gemini_client", lambda *a, **kw: FakeClient())
    monkeypatch.delenv("GEMINI_RESEARCH_MODEL", raising=False)
    monkeypatch.delenv("GEMINI_STORY_MODEL", raising=False)
    monkeypatch.delenv("GEMINI_IMAGE_MODEL", raising=False)
    cfg = Settings(_env_file=None)
    assert cfg.gemini_research_model == "gemini-4-hydrogen"
    assert cfg.gemini_story_model == "gemini-4-hydrogen"
    assert cfg.gemini_image_model == "gemini-nano-banana-2.1"

    provider = GeminiImageProvider(cfg)
    raw_bytes, mime_type = await provider.generate_reference_image(
        prompt="Temple at dawn",
        aspect_ratio="youtube_shorts_9_16",
    )
    assert raw_bytes == b"fake-img"
    assert mime_type == "image/png"
    assert captured["model"] == "gemini-nano-banana-2.1"
    assert "response_modalities" not in captured
    assert captured["response_format"] == {
        "type": "image",
        "aspect_ratio": "9:16",
        "image_size": "1K",
    }
