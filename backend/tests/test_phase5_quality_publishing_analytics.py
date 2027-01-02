"""Automated tests for Phase 5 Quality Agent, Approval Gate, YouTube OAuth/Upload, and Analytics."""

from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.agents.base import (
    BaseQualityProvider,
    BaseYouTubePublisher,
    EditorialQAResult,
    YouTubeChannelInfo,
    YouTubeTokenBundle,
    YouTubeUploadResult,
    YouTubeVideoStats,
)
from app.core.config import Settings
from app.core.security import create_oauth_state_token
from app.models.enums import (
    GeneratedVideoType,
    QAStatus,
    SourceClassification,
    StoryApprovalStatus,
)
from app.models.story import Story, StorySource
from app.models.user import User
from app.models.video import GeneratedVideo
from app.schemas.phase5 import (
    QARunRequest,
    VideoApprovalRequest,
    YouTubeConnectRequest,
    YouTubeUploadRequest,
)
from app.services.analytics_service import get_project_analytics
from app.services.publishing_service import (
    PublishingPreconditionError,
    connect_youtube_account,
    upload_project_video_to_youtube,
)
from app.services.qa_service import VideoApprovalError, review_video_approval, run_quality_check
from tests.test_video_jobs import MockGCSService


class MockQualityProvider(BaseQualityProvider):
    async def evaluate_project(
        self,
        *,
        topic_query: str,
        category: str,
        screenplay_markdown: str,
        source_citations: list[str],
        subtitle_excerpt: str | None,
        video_format: str,
    ) -> EditorialQAResult:
        return EditorialQAResult(
            scriptural_faithfulness_score=0.95,
            narrative_coherence_score=0.92,
            youtube_policy_safe=True,
            summary="Screenplay faithfully distinguishes Mahabharata scripture and adheres to YouTube guidelines.",
            warnings=[],
            recommendations=["Include Valmiki/Vyasa citation in pinned video description."],
        )


class MockYouTubePublisher(BaseYouTubePublisher):
    def __init__(self) -> None:
        self.uploaded_titles: list[str] = []

    async def exchange_code(self, *, code: str, redirect_uri: str) -> YouTubeTokenBundle:
        return YouTubeTokenBundle(
            access_token=f"ya29.mock-access-{code}",
            refresh_token="1//mock-refresh-token",
            expires_in=3600,
            scope="https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly",
        )

    async def refresh_access_token(self, *, refresh_token: str) -> YouTubeTokenBundle:
        return YouTubeTokenBundle(
            access_token="ya29.refreshed-token",
            refresh_token=refresh_token,
            expires_in=3600,
            scope="https://www.googleapis.com/auth/youtube.upload",
        )

    async def fetch_channel_info(self, *, access_token: str) -> YouTubeChannelInfo:
        return YouTubeChannelInfo(
            channel_id="UC_MYTHVERSE_001",
            channel_title="Mythverse Official",
            channel_handle="@MythverseOfficial",
        )

    async def upload_video(
        self,
        *,
        access_token: str,
        video_file_path: str,
        title: str,
        description: str,
        tags: list[str],
        privacy_status: str,
        category_id: str = "27",
    ) -> YouTubeUploadResult:
        self.uploaded_titles.append(title)
        assert Path(video_file_path).exists()
        return YouTubeUploadResult(
            external_video_id="yt_vid_999",
            external_url="https://www.youtube.com/watch?v=yt_vid_999",
            privacy_status=privacy_status,
        )

    async def fetch_video_statistics(
        self,
        *,
        access_token: str,
        video_id: str,
    ) -> YouTubeVideoStats:
        return YouTubeVideoStats(
            external_video_id=video_id,
            views=12500,
            likes=940,
            comments=87,
        )


def _setup_project_with_rendered_video(
    client: TestClient, db_session: Session, *, resolution: str = "1080x1920"
):
    reg = client.post(
        "/api/auth/register",
        json={
            "email": f"phase5_{resolution}@mythverse.ai",
            "full_name": "Phase5 Creator",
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
            "title": "Karna & The Sun Armour",
            "topic_category": "mahabharata",
            "topic_query": "The birth and kavacha kundala legend of Karna",
            "primary_language": "en",
            "target_languages": ["en", "hi"],
            "video_format": "youtube_shorts_9_16",
            "target_duration_seconds": 45,
        },
    )
    assert proj.status_code == 201
    project_id = UUID(proj.json()["id"])

    story = Story(
        project_id=project_id,
        version=1,
        language="en",
        title="Karna's Golden Armour",
        logline="A warrior born with divine radiance chooses loyalty over fear.",
        screenplay_markdown="## Scene 1\nAt dawn by the river, Surya's light gleams.",
        accuracy_review_status=StoryApprovalStatus.APPROVED,
        is_approved_for_video=True,
        approved_at=datetime.now(timezone.utc),
    )
    db_session.add(story)
    db_session.flush()

    db_session.add(
        StorySource(
            project_id=project_id,
            story_id=story.id,
            source_title="Mahabharata Vana Parva",
            classification=SourceClassification.PRIMARY_SCRIPTURE,
            citation_reference="Kundalakarana Parva Section 300-310",
            excerpt_summary="Vyasa narrates Surya warning Karna before Indra arrives in disguise.",
        )
    )

    video = GeneratedVideo(
        project_id=project_id,
        language="en",
        video_type=GeneratedVideoType.FINAL_RENDER,
        aspect_ratio="9:16",
        duration_seconds=42.5,
        resolution=resolution,
        gcs_uri="gs://mythverse-test-bucket/projects/renders/en/final.mp4",
    )
    db_session.add(video)
    db_session.commit()
    db_session.refresh(video)
    return headers, user, project_id, video


def test_youtube_connect_returns_503_when_oauth_client_missing(client: TestClient, db_session: Session):
    headers, _, _, _ = _setup_project_with_rendered_video(client, db_session)
    res = client.post("/api/publishing/youtube/connect", headers=headers, json={})
    assert res.status_code == 503
    assert "YOUTUBE_CLIENT_ID" in res.json()["detail"]


@pytest.mark.anyio
async def test_phase5_qa_approval_youtube_upload_and_analytics(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
):
    headers, user, project_id, video = _setup_project_with_rendered_video(client, db_session)
    cfg = Settings(
        app_env="test",
        gcs_media_bucket="mythverse-test-bucket",
        youtube_client_id="yt-client-id-test",
        youtube_client_secret="yt-client-secret-test",
    )
    mock_yt = MockYouTubePublisher()
    mock_gcs = MockGCSService()

    # 1. Quality Agent runs deterministic + optional Gemini editorial audit -> PASSED
    qa_report = await run_quality_check(
        db_session,
        project_id,
        video.id,
        user,
        QARunRequest(include_ai_editorial_check=True),
        quality_provider=MockQualityProvider(),
        settings=cfg,
    )
    assert qa_report.qa_status == QAStatus.PASSED
    assert qa_report.passed_critical_checks is True
    assert qa_report.editorial_audit_status == "completed"
    assert qa_report.editorial_audit is not None

    # 2. Publishing must fail before Step 14 manual user approval
    dummy_mp4 = tmp_path / "approved_render.mp4"
    dummy_mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64)

    await connect_youtube_account(
        db_session,
        user,
        YouTubeConnectRequest(
            authorization_code="auth-code-1234",
            state_token=create_oauth_state_token(str(user.id)),
        ),
        publisher=mock_yt,
        settings=cfg,
    )

    with pytest.raises(PublishingPreconditionError):
        await upload_project_video_to_youtube(
            db_session,
            user,
            YouTubeUploadRequest(
                project_id=project_id,
                video_id=video.id,
                title="Karna's Golden Armour #Shorts",
                description="Primary Mahabharata source citation included.",
                tags=["Mahabharata", "Karna"],
                privacy_status="private",
            ),
            publisher=mock_yt,
            gcs_service=mock_gcs,
            settings=cfg,
            local_video_override=dummy_mp4,
        )

    # 3. User approves video in Step 14 gate
    approved_video = review_video_approval(
        db_session,
        project_id,
        video.id,
        user,
        VideoApprovalRequest(approved=True, reviewer_notes="Verified Vyasa citations cleanly."),
        gcs_service=mock_gcs,
    )
    assert approved_video.user_approved is True

    # 4. Upload to YouTube via Data API v3 publisher (Step 15)
    pub_job = await upload_project_video_to_youtube(
        db_session,
        user,
        YouTubeUploadRequest(
            project_id=project_id,
            video_id=video.id,
            title="Karna's Golden Armour #Shorts",
            description="Primary Mahabharata source citation included.",
            tags=["Mahabharata", "Karna"],
            privacy_status="private",
        ),
        publisher=mock_yt,
        gcs_service=mock_gcs,
        settings=cfg,
        local_video_override=dummy_mp4,
    )
    assert pub_job.status.value == "published"
    assert pub_job.external_video_id == "yt_vid_999"
    assert mock_yt.uploaded_titles == ["Karna's Golden Armour #Shorts"]

    # 5. Analytics syncs live stats from YouTube & aggregates all DB metrics
    analytics = await get_project_analytics(
        db_session,
        project_id,
        user,
        sync_youtube=True,
        publisher=mock_yt,
        settings=cfg,
    )
    assert analytics.pipeline.current_step == 15
    assert analytics.pipeline.completion_percentage == 100
    assert analytics.qa_passed_videos == 1
    assert analytics.user_approved_videos == 1
    assert analytics.source_breakdown[0].classification == "primary_scripture"
    assert analytics.youtube.published_videos_count == 1
    assert analytics.youtube.total_views == 12500
    assert analytics.youtube.total_likes == 940
    assert analytics.youtube.live_sync_status == "synced"

    # 6. Verify REST GET routes return real persisted connection, jobs, and analytics (never tokens!)
    pub_res = client.get(f"/api/publishing/{project_id}", headers=headers)
    assert pub_res.status_code == 200
    assert pub_res.json()["youtube_connection"]["connected"] is True
    assert pub_res.json()["youtube_connection"]["channel_title"] == "Mythverse Official"
    assert "encrypted_access_token" not in pub_res.text
    assert "ya29.mock" not in pub_res.text

    analytics_res = client.get(f"/api/analytics/{project_id}", headers=headers)
    assert analytics_res.status_code == 200
    assert analytics_res.json()["youtube"]["total_views"] == 12500


@pytest.mark.anyio
async def test_flagged_qa_blocks_approval_unless_overridden(
    client: TestClient,
    db_session: Session,
):
    headers, user, project_id, video = _setup_project_with_rendered_video(
        client,
        db_session,
        resolution="640x480",  # Mismatches 1080x1920 Shorts format
    )
    qa_res = client.post(
        f"/api/publishing/{project_id}/videos/{video.id}/qa",
        headers=headers,
        json={"include_ai_editorial_check": False},
    )
    assert qa_res.status_code == 200
    assert qa_res.json()["qa_status"] == "flagged"

    approve_http = client.post(
        f"/api/publishing/{project_id}/videos/{video.id}/approve",
        headers=headers,
        json={"approved": True},
    )
    assert approve_http.status_code == 400

    with pytest.raises(VideoApprovalError):
        review_video_approval(
            db_session,
            project_id,
            video.id,
            user,
            VideoApprovalRequest(approved=True),
        )


@pytest.mark.anyio
async def test_local_disk_render_signed_url_qa_and_youtube_upload_without_gcs(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    import subprocess
    import wave

    from app.core.config import get_settings
    from app.models.enums import SupportedLanguage
    from app.models.media import Narration
    from app.schemas.phase4 import RenderRequest
    from app.services.ffmpeg_service import FFmpegEditingService
    from app.services.gcs_service import GCSStorageService
    from app.services.render_service import render_final_project_video

    monkeypatch.setenv("LOCAL_MEDIA_DIR", str(tmp_path))
    monkeypatch.setenv("GCS_MEDIA_BUCKET", "")
    get_settings.cache_clear()
    try:
        headers, user, project_id, _ = _setup_project_with_rendered_video(
            client,
            db_session,
            resolution="1080x1920",
        )
        cfg = get_settings()
        gcs = GCSStorageService(cfg)
        ffmpeg = FFmpegEditingService()
        assert cfg.gcs_configured is False
        assert ffmpeg.is_available()

        # Store 2 local:// scene clips & 1 local:// narration WAV without GCS
        clip_src = tmp_path / "src_clip.mp4"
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
                str(clip_src),
            ],
            check=True,
            capture_output=True,
        )
        clip_bytes = clip_src.read_bytes()
        for idx in range(2):
            clip_uri = gcs.upload_or_store_bytes(
                object_path=f"projects/{project_id}/clips/scene_{idx}.mp4",
                data=clip_bytes,
                content_type="video/mp4",
            )
            assert clip_uri.startswith("local://")
            db_session.add(
                GeneratedVideo(
                    project_id=project_id,
                    language="en",
                    video_type=GeneratedVideoType.SCENE_CLIP,
                    aspect_ratio="9:16",
                    duration_seconds=1.0,
                    resolution="720x1280",
                    gcs_uri=clip_uri,
                )
            )

        wav_path = tmp_path / "src_narr.wav"
        with wave.open(str(wav_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(b"\x00\x00" * 16000)
        narr_uri = gcs.upload_or_store_bytes(
            object_path=f"projects/{project_id}/narrations/en/narr.wav",
            data=wav_path.read_bytes(),
            content_type="audio/wav",
        )
        db_session.add(
            Narration(
                project_id=project_id,
                language="en",
                voice_name="Kore",
                script_text="Arise on Kurukshetra.",
                duration_seconds=1.0,
                gcs_uri=narr_uri,
                status="completed",
            )
        )
        db_session.commit()

        # Render final video purely from local:// clips without GCS_MEDIA_BUCKET
        render_res = render_final_project_video(
            db_session,
            project_id,
            user,
            RenderRequest(language=SupportedLanguage.ENGLISH, include_subtitles=False),
            ffmpeg_service=ffmpeg,
            gcs_service=gcs,
            settings=cfg,
        )
        assert render_res.gcs_uri.startswith("local://")
        assert render_res.signed_video_url is not None
        assert render_res.signed_video_url.startswith("/api/media/local/")

        # Verify signed streaming endpoint serves MP4 and rejects tampering/traversal
        dl_res = client.get(render_res.signed_video_url)
        assert dl_res.status_code == 200
        assert len(dl_res.content) > 1000

        bad_sig = client.get(render_res.signed_video_url.rsplit("=", 1)[0] + "=tampered")
        assert bad_sig.status_code == 403

        traversal = client.get("/api/media/local/%2e%2e/secret.mp4?expires=9999999999&sig=bad")
        assert traversal.status_code == 400

        # Quality Agent passes storage_uri_present for local:// MP4 and approval succeeds
        qa_report = await run_quality_check(
            db_session,
            project_id,
            render_res.id,
            user,
            QARunRequest(include_ai_editorial_check=False),
            gcs_service=gcs,
            settings=cfg,
        )
        assert qa_report.qa_status == QAStatus.PASSED
        assert any(c.check_name == "storage_uri_present" and c.passed for c in qa_report.checks)

        approved_video = review_video_approval(
            db_session,
            project_id,
            render_res.id,
            user,
            VideoApprovalRequest(approved=True),
        )
        assert approved_video.user_approved is True

        # Connect YouTube & upload directly from local:// file without local_video_override or GCS
        yt_cfg = Settings(
            youtube_client_id="yt-client-id",
            youtube_client_secret="yt-client-secret",
            youtube_redirect_uri="http://localhost:8000/api/publishing/youtube/callback",
            local_media_dir=str(tmp_path),
        )
        mock_yt = MockYouTubePublisher()
        await connect_youtube_account(
            db_session,
            user,
            YouTubeConnectRequest(authorization_code="local-auth-code"),
            publisher=mock_yt,
            settings=yt_cfg,
        )
        pub_job = await upload_project_video_to_youtube(
            db_session,
            user,
            YouTubeUploadRequest(
                project_id=project_id,
                video_id=render_res.id,
                title="Local Disk Render to YouTube",
                description="Rendered via FFmpeg local fallback and uploaded cleanly.",
                tags=["MythverseAI"],
                privacy_status="private",
            ),
            publisher=mock_yt,
            gcs_service=gcs,
            settings=yt_cfg,
        )
        assert pub_job.status.value == "published"
        assert pub_job.external_video_id == "yt_vid_999"
        assert mock_yt.uploaded_titles == ["Local Disk Render to YouTube"]
    finally:
        get_settings.cache_clear()


@pytest.mark.anyio
async def test_analytics_handles_undecryptable_youtube_token(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    from app.core.security import TokenValidationError
    from app.services import analytics_service

    _, user, project_id, render_video = _setup_project_with_rendered_video(
        client, db_session, resolution="token-check"
    )
    render_video.qa_status = QAStatus.PASSED
    render_video.user_approved = True
    db_session.commit()
    cfg = Settings(
        youtube_client_id="yt-client-id",
        youtube_client_secret="yt-client-secret",
        youtube_redirect_uri="http://localhost:8000/api/publishing/youtube/callback",
    )
    mock_yt = MockYouTubePublisher()
    await connect_youtube_account(
        db_session,
        user,
        YouTubeConnectRequest(authorization_code="analytics-err-code"),
        publisher=mock_yt,
        settings=cfg,
    )

    await upload_project_video_to_youtube(
        db_session,
        user,
        YouTubeUploadRequest(
            project_id=project_id,
            video_id=render_video.id,
            title="Token Rotation Check",
            description="Verifies analytics sync degrades gracefully on rotated JWT secret.",
            tags=["MythverseAI"],
            privacy_status="private",
        ),
        publisher=mock_yt,
        gcs_service=MockGCSService(),
        settings=cfg,
        local_video_override=Path(__file__),
    )

    async def _fail_decrypt(*args, **kwargs):
        raise TokenValidationError("Stored OAuth credential could not be decrypted.")

    monkeypatch.setattr(analytics_service, "ensure_fresh_access_token", _fail_decrypt)
    analytics = await get_project_analytics(
        db_session,
        project_id,
        user,
        sync_youtube=True,
        publisher=mock_yt,
        settings=cfg,
    )
    assert analytics.youtube.live_sync_status.startswith("sync_failed:")
    assert "decrypted" in analytics.youtube.live_sync_status

