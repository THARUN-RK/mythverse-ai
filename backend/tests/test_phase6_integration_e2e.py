"""Phase 6 full Step 1-to-Step 15 end-to-end integration test across PostgreSQL and FFmpeg."""

import subprocess
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import create_oauth_state_token
from app.models.enums import QAStatus, SupportedLanguage, VideoJobStatus
from app.models.user import User
from app.schemas.phase4 import RenderRequest, TranslationGenerateRequest, VoiceGenerateRequest
from app.schemas.phase5 import (
    QARunRequest,
    VideoApprovalRequest,
    YouTubeConnectRequest,
    YouTubeUploadRequest,
)
from app.schemas.story import SceneGenerateRequest, StoryGenerateRequest
from app.schemas.video import VideoGenerateRequest
from app.services.analytics_service import get_project_analytics
from app.services.ffmpeg_service import FFmpegEditingService
from app.services.publishing_service import connect_youtube_account, upload_project_video_to_youtube
from app.services.qa_service import review_video_approval, run_quality_check
from app.services.render_service import render_final_project_video
from app.services.scene_character_service import (
    generate_scene_reference_image,
    generate_scenes_and_characters,
)
from app.services.story_service import generate_story_with_agents
from app.services.translation_service import generate_translations
from app.services.veo_service import VertexAIVeoProvider
from app.services.video_job_service import create_and_dispatch_video_job, sync_and_get_video_job
from app.services.voice_service import generate_voice_narration
from app.workers.video_worker import execute_video_job_task
from tests.test_agents_phase3 import (
    MockCharacterAgent,
    MockImageAgent,
    MockResearchAgent,
    MockSceneAgent,
    MockStoryAgent,
)
from tests.test_phase4_media_pipeline import MockTranslationProvider, MockVoiceProvider
from tests.test_phase5_quality_publishing_analytics import MockQualityProvider, MockYouTubePublisher
from tests.test_video_jobs import MockGCSService, MockTaskDispatcher


class InMemoryGCSService(MockGCSService):
    """Test-only GCS stand-in supporting real upload_bytes and download_to_file round-trips."""

    def download_to_file(self, *, gcs_uri: str, destination_path: str) -> str:
        _, blob_path = self.parse_gcs_uri(gcs_uri)
        data = self.uploaded[blob_path]
        Path(destination_path).write_bytes(data)
        return destination_path


class RealClipMockVeoProvider(VertexAIVeoProvider):
    """Mock Veo provider returning valid FFmpeg-generated MP4 bytes for E2E pipeline tests."""

    def __init__(self, mp4_bytes: bytes) -> None:
        super().__init__(Settings(gcp_project_id="test-proj", gcp_region="asia-south1"))
        self.mp4_bytes = mp4_bytes

    async def submit_clip_job(self, **kwargs) -> str:
        return "projects/test-proj/locations/asia-south1/operations/veo-e2e-001"

    async def poll_operation(self, operation_id: str):
        return {
            "done": True,
            "error": None,
            "video_uri": None,
            "video_bytes": self.mp4_bytes,
            "mime_type": "video/mp4",
        }


@pytest.mark.anyio
async def test_complete_mythverse_15_step_production_pipeline(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
):
    # Pre-generate real valid 1-second vertical MP4 via FFmpeg to simulate Veo clip bytes
    sample_mp4 = tmp_path / "veo_clip.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=#0b1120:s=720x1280:d=1",
            "-c:v",
            "libx264",
            str(sample_mp4),
        ],
        check=True,
        capture_output=True,
    )
    clip_bytes = sample_mp4.read_bytes()

    cfg = Settings(
        app_env="test",
        gcp_project_id="test-proj",
        gcp_region="asia-south1",
        gcs_media_bucket="mythverse-test-bucket",
        cloud_tasks_queue="mythverse-video-jobs",
        cloud_run_worker_url="https://worker.invalid/execute",
        gemini_api_key="test-gemini-key",
        youtube_client_id="yt-client-e2e",
        youtube_client_secret="yt-secret-e2e",
    )
    gcs = InMemoryGCSService()
    tasks = MockTaskDispatcher()
    veo = RealClipMockVeoProvider(clip_bytes)
    ffmpeg = FFmpegEditingService()
    yt = MockYouTubePublisher()

    # Step 1: Register & create project
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "e2e_director@mythverse.ai",
            "full_name": "E2E Director",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    user = db_session.get(User, UUID(reg.json()["user"]["id"]))
    assert user is not None

    proj_res = client.post(
        "/api/projects",
        headers=headers,
        json={
            "title": "Bhishma Pratigya",
            "topic_category": "mahabharata",
            "topic_query": "Devavrata takes the sacred vow on the banks of the Ganga",
            "primary_language": "en",
            "target_languages": ["en", "hi", "kn"],
            "video_format": "youtube_shorts_9_16",
            "target_duration_seconds": 30,
            "cost_limit_usd": 15.0,
        },
    )
    assert proj_res.status_code == 201
    project_id = UUID(proj_res.json()["id"])

    # Step 2-3: Research & Story Agents (LangGraph)
    story = await generate_story_with_agents(
        db_session,
        user,
        StoryGenerateRequest(project_id=project_id, use_web_grounding=True),
        research_provider=MockResearchAgent(),
        story_provider=MockStoryAgent(),
        settings=cfg,
    )
    assert len(story.sources) == 2

    approve_story = client.post(
        f"/api/stories/{story.id}/approve",
        headers=headers,
        json={"approved": True},
    )
    assert approve_story.status_code == 200

    # Step 4: Multilingual Translation (HI + KN) + SRT subtitles
    tr_res = await generate_translations(
        db_session,
        user,
        TranslationGenerateRequest(
            project_id=project_id,
            story_id=story.id,
            target_languages=[SupportedLanguage.HINDI, SupportedLanguage.KANNADA],
        ),
        translation_provider=MockTranslationProvider(),
        gcs_service=gcs,
        settings=cfg,
    )
    assert len(tr_res.translated_stories) == 2
    assert len(tr_res.subtitles) == 2

    # Step 5-7: Character extraction, Scene breakdown, and Reference Image generation
    sc_res = await generate_scenes_and_characters(
        db_session,
        user,
        SceneGenerateRequest(project_id=project_id, story_id=story.id),
        character_provider=MockCharacterAgent(),
        scene_provider=MockSceneAgent(),
        settings=cfg,
    )
    assert len(sc_res.scenes) == 2
    assert len(sc_res.characters) == 1

    img_scene = await generate_scene_reference_image(
        db_session,
        sc_res.scenes[0].id,
        user,
        image_provider=MockImageAgent(),
        gcs_service=gcs,
        settings=cfg,
    )
    assert img_scene.reference_image_gcs_uri is not None

    # Step 8-10: Async Veo VideoJob -> Cloud Tasks Worker -> Polling -> Private GCS storage
    job = create_and_dispatch_video_job(
        db_session,
        user,
        VideoGenerateRequest(
            project_id=project_id,
            scene_id=sc_res.scenes[0].id,
            prompt=sc_res.scenes[0].visual_prompt,
            duration_seconds=6,
            reference_image_gcs_uri=img_scene.reference_image_gcs_uri,
        ),
        dispatcher=tasks,
        gcs_service=gcs,
        settings=cfg,
    )
    assert job.generation_status == VideoJobStatus.DISPATCHED
    await execute_video_job_task(
        db_session,
        tasks.dispatched[0],
        veo_provider=veo,
        gcs_service=gcs,
        settings=cfg,
    )
    completed_job = await sync_and_get_video_job(
        db_session, job.id, user, veo_provider=veo, gcs_service=gcs
    )
    assert completed_job.generation_status == VideoJobStatus.SUCCEEDED
    assert completed_job.output_gcs_uri is not None

    # Step 11: Voice Agent multilingual narration (Hindi)
    narr = await generate_voice_narration(
        db_session,
        user,
        VoiceGenerateRequest(project_id=project_id, language=SupportedLanguage.HINDI, voice_name="Kore"),
        voice_provider=MockVoiceProvider(),
        gcs_service=gcs,
        settings=cfg,
    )
    assert narr.gcs_uri is not None

    # Step 12: FFmpeg Editing Agent pulls Veo clip + narration + SRT straight from GCS -> uploads final render!
    final_render = render_final_project_video(
        db_session,
        project_id,
        user,
        RenderRequest(language=SupportedLanguage.HINDI, include_subtitles=True, bgm_volume=0.12),
        ffmpeg_service=ffmpeg,
        gcs_service=gcs,
        settings=cfg,
    )
    assert final_render.resolution == "1080x1920"
    assert final_render.gcs_uri.startswith("gs://mythverse-test-bucket/")

    # Step 13-14: Quality Agent & User Approval Gate
    qa = await run_quality_check(
        db_session,
        project_id,
        final_render.id,
        user,
        QARunRequest(include_ai_editorial_check=True),
        quality_provider=MockQualityProvider(),
        settings=cfg,
    )
    assert qa.qa_status == QAStatus.PASSED

    approved_vid = review_video_approval(
        db_session,
        project_id,
        final_render.id,
        user,
        VideoApprovalRequest(approved=True, reviewer_notes="Final Shorts master verified."),
        gcs_service=gcs,
    )
    assert approved_vid.user_approved is True

    # Step 15: Connect YouTube OAuth2 & Upload Final Render from GCS -> Sync Analytics
    await connect_youtube_account(
        db_session,
        user,
        YouTubeConnectRequest(
            authorization_code="e2e-oauth-code",
            state_token=create_oauth_state_token(str(user.id)),
        ),
        publisher=yt,
        settings=cfg,
    )
    pub_job = await upload_project_video_to_youtube(
        db_session,
        user,
        YouTubeUploadRequest(
            project_id=project_id,
            video_id=final_render.id,
            title="Bhishma Pratigya | Mahabharata #Shorts",
            description="Based on BORI Critical Edition Adi Parva.",
            tags=["Mahabharata", "Bhishma"],
            privacy_status="private",
        ),
        publisher=yt,
        gcs_service=gcs,
        settings=cfg,
    )
    assert pub_job.status.value == "published"

    analytics = await get_project_analytics(
        db_session, project_id, user, sync_youtube=True, publisher=yt, settings=cfg
    )
    assert analytics.pipeline.current_step == 15
    assert analytics.pipeline.completion_percentage == 100
    assert analytics.pipeline.project_status == "published"
    assert analytics.youtube.published_videos_count == 1
    assert analytics.youtube.total_views == 12500

    # Verify cost monitoring ledger and media gallery API endpoints match
    cost_res = client.get("/api/cost", headers=headers)
    assert cost_res.status_code == 200
    assert float(cost_res.json()["total_estimated_cost_usd"]) > 0.0

    media_res = client.get(f"/api/media/{project_id}", headers=headers)
    assert media_res.status_code == 200
    assert len(media_res.json()["items"]) >= 2
