"""Automated tests for Phase 4 Translation, Voice TTS, SRT subtitles, and real FFmpeg assembly."""

import io
import subprocess
import wave
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.agents.base import (
    BaseTranslationProvider,
    BaseVoiceProvider,
    TranslatedSceneLine,
    TranslatedScriptResult,
)
from app.core.config import Settings
from app.models.enums import SupportedLanguage, VideoFormat
from app.models.media import Subtitle
from app.models.scene import Scene
from app.models.story import Story
from app.models.user import User
from app.schemas.phase4 import RenderRequest, TranslationGenerateRequest, VoiceGenerateRequest
from app.services.ffmpeg_service import FFmpegEditingService
from app.services.render_service import render_final_project_video
from app.services.translation_service import build_srt_from_lines, generate_translations
from app.services.voice_service import generate_voice_narration
from tests.test_video_jobs import MockGCSService


def _make_silent_wav_bytes(duration_seconds: float = 1.0, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * int(duration_seconds * sample_rate))
    return buf.getvalue()


class MockTranslationProvider(BaseTranslationProvider):
    async def translate_script(
        self,
        *,
        title: str,
        logline: str | None,
        screenplay_markdown: str,
        moral_takeaway: str | None,
        source_language: str,
        target_language: str,
        scene_narrations: list[tuple[int, str]],
    ) -> TranslatedScriptResult:
        label = "हिन्दी" if target_language == "hi" else "ಕನ್ನಡ"
        return TranslatedScriptResult(
            target_language=target_language,
            title=f"{title} ({label})",
            logline=f"[{target_language}] {logline or title}",
            screenplay_markdown=f"## [{target_language}]\n{screenplay_markdown}",
            moral_takeaway=f"[{target_language}] {moral_takeaway or 'Dharma endures.'}",
            scene_narrations=[
                TranslatedSceneLine(
                    scene_number=num,
                    translated_narration=f"[{target_language}] {text}",
                )
                for num, text in scene_narrations
            ],
        )


class MockVoiceProvider(BaseVoiceProvider):
    async def synthesize_speech(
        self,
        *,
        text: str,
        language: str,
        voice_name: str,
        style_hint: str,
    ) -> tuple[bytes, str, float]:
        return _make_silent_wav_bytes(1.5), "audio/wav", 1.5


def _setup_project_with_story_and_scenes(client: TestClient, db_session: Session):
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "phase4_creator@mythverse.ai",
            "full_name": "Phase4 Creator",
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
            "title": "Gita Wisdom on Kurukshetra",
            "topic_category": "bhagavad_gita",
            "topic_query": "Explore Nishkama Karma in Bhagavad Gita Chapter 2.",
            "primary_language": "en",
            "target_languages": ["en", "hi", "kn"],
            "video_format": "youtube_shorts_9_16",
            "target_duration_seconds": 30,
        },
    )
    assert proj.status_code == 201
    project_id = UUID(proj.json()["id"])

    story = Story(
        project_id=project_id,
        version=1,
        language="en",
        title="The Song of Steadfast Duty",
        logline="Krishna counsels Arjuna on action without attachment.",
        screenplay_markdown="## Scene 1\nAt dawn on Kurukshetra, stillness surrounds the chariot.",
        moral_takeaway="Act with excellence while surrendering anxiety over outcomes.",
        is_approved_for_video=True,
    )
    db_session.add(story)
    db_session.flush()

    db_session.add_all(
        [
            Scene(
                project_id=project_id,
                story_id=story.id,
                scene_number=1,
                title="Dawn on Kurukshetra",
                setting_description="Golden sunrise across misty plain",
                narration_text="At dawn on Kurukshetra, stillness surrounds the chariot.",
                visual_prompt="Wide cinematic chariot silhouette at sunrise",
                duration_seconds=4,
            ),
            Scene(
                project_id=project_id,
                story_id=story.id,
                scene_number=2,
                title="Counsel of Nishkama Karma",
                setting_description="Close golden light on warrior's calm gaze",
                narration_text="Focus upon righteous action alone, never anxiety for reward.",
                visual_prompt="Dignified close portrait bathed in morning sunbeams",
                duration_seconds=4,
            ),
        ]
    )
    db_session.commit()
    return headers, user, project_id


def test_srt_builder_generates_valid_timestamps():
    srt = build_srt_from_lines([(1, "Line one", 4), (2, "Line two", 6)])
    assert "00:00:00,000 --> 00:00:04,000" in srt
    assert "00:00:04,000 --> 00:00:10,000" in srt


@pytest.mark.anyio
async def test_translation_voice_and_real_ffmpeg_render_pipeline(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
):
    headers, user, project_id = _setup_project_with_story_and_scenes(client, db_session)
    gcs = MockGCSService()
    cfg = Settings(
        gemini_api_key="test-key",
        gcp_project_id="test-proj",
        gcs_media_bucket="mythverse-test-bucket",
    )

    # 1. Generate translations & SRT tracks across EN / HI / KN
    tr_res = await generate_translations(
        db_session,
        user,
        TranslationGenerateRequest(
            project_id=project_id,
            target_languages=[
                SupportedLanguage.ENGLISH,
                SupportedLanguage.HINDI,
                SupportedLanguage.KANNADA,
            ],
        ),
        translation_provider=MockTranslationProvider(),
        gcs_service=gcs,
        settings=cfg,
    )
    assert len(tr_res.translated_stories) == 2  # HI and KN localized stories
    assert len(tr_res.subtitles) == 3  # EN, HI, KN SRT tracks

    # 2. Generate Voice narration in Kannada
    narr_res = await generate_voice_narration(
        db_session,
        user,
        VoiceGenerateRequest(
            project_id=project_id,
            language=SupportedLanguage.KANNADA,
            voice_name="Kore",
        ),
        voice_provider=MockVoiceProvider(),
        gcs_service=gcs,
        settings=cfg,
    )
    assert narr_res.language == "kn"
    assert narr_res.duration_seconds == 1.5
    assert narr_res.signed_audio_url is not None

    # 3. Synthesize 2 real short MP4 test clips + real WAV narration + BGM using FFmpeg,
    # then verify render_final_project_video assembles them to exact 1080x1920 Shorts output!
    ffmpeg = FFmpegEditingService()
    assert ffmpeg.is_available()

    clip1 = tmp_path / "clip1.mp4"
    clip2 = tmp_path / "clip2.mp4"
    narr_wav = tmp_path / "narr_kn.wav"
    bgm_wav = tmp_path / "bgm.wav"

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
            str(clip1),
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=#1b243b:s=720x1280:d=1",
            "-c:v",
            "libx264",
            str(clip2),
        ],
        check=True,
        capture_output=True,
    )
    narr_wav.write_bytes(_make_silent_wav_bytes(2.0))
    bgm_wav.write_bytes(_make_silent_wav_bytes(2.0))

    render_res = render_final_project_video(
        db_session,
        project_id,
        user,
        RenderRequest(language=SupportedLanguage.KANNADA, include_subtitles=True, bgm_volume=0.15),
        ffmpeg_service=ffmpeg,
        gcs_service=gcs,
        settings=cfg,
        local_clip_overrides=[clip1, clip2],
        local_narration_overrides=[narr_wav],
        local_bgm_path=bgm_wav,
    )
    assert render_res.aspect_ratio == "9:16"
    assert render_res.resolution == "1080x1920"
    assert render_res.duration_seconds and render_res.duration_seconds >= 1.8
    assert render_res.signed_video_url is not None

    # 4. Verify REST GET endpoints return the persisted records cleanly
    get_tr = client.get(f"/api/translation/{project_id}", headers=headers)
    assert get_tr.status_code == 200
    assert len(get_tr.json()["subtitles"]) == 3

    get_voice = client.get(f"/api/voice/{project_id}", headers=headers)
    assert get_voice.status_code == 200
    assert len(get_voice.json()["narrations"]) == 1

    get_render = client.get(f"/api/render/{project_id}", headers=headers)
    assert get_render.status_code == 200
    assert get_render.json()["ffmpeg_available"] is True
    assert len(get_render.json()["videos"]) == 1


def test_render_endpoint_rejects_when_no_scene_clips_exist(client: TestClient, db_session: Session):
    headers, _, project_id = _setup_project_with_story_and_scenes(client, db_session)
    res = client.post(
        f"/api/render/{project_id}",
        headers=headers,
        json={"language": "en", "include_subtitles": True},
    )
    assert res.status_code == 400
    assert "No generated Veo scene clips" in res.json()["detail"]


def test_subtitle_route_returns_503_on_storage_error(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    from app.services import gcs_service
    from app.services.gcs_service import GCSStorageError

    def _fail_store(self, *args, **kwargs):
        raise GCSStorageError("Storage backend unavailable.")

    monkeypatch.setattr(gcs_service.GCSStorageService, "upload_or_store_bytes", _fail_store)
    headers, _, project_id = _setup_project_with_story_and_scenes(client, db_session)
    res = client.post(
        "/api/translation/subtitles",
        headers=headers,
        json={
            "project_id": str(project_id),
            "language": "en",
            "format": "srt",
            "content": "1\n00:00:00,000 --> 00:00:03,000\nDawn breaks.\n",
        },
    )
    assert res.status_code == 503
    assert "unavailable" in res.json()["detail"]
