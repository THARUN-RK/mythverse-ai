"""Automated tests for project media listing, provider settings, and cost endpoints."""

from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.enums import GeneratedVideoType, QAStatus
from app.models.video import GeneratedVideo


def _auth_and_project(client: TestClient, email: str):
    reg = client.post(
        "/api/auth/register",
        json={"email": email, "full_name": "Media Tester", "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    proj = client.post(
        "/api/projects",
        headers=headers,
        json={
            "title": "Hanuman Crossing the Ocean",
            "topic_category": "ramayana",
            "topic_query": "Sundara Kanda leap from Mahendragiri toward Lanka.",
            "primary_language": "kn",
            "target_languages": ["kn", "hi", "en"],
            "video_format": "youtube_long_16_9",
            "target_duration_seconds": 180,
        },
    )
    assert proj.status_code == 201
    return headers, proj.json()["id"]


def test_media_listing_and_cross_user_isolation(client: TestClient, db_session: Session):
    headers_a, project_id = _auth_and_project(client, "media_a@mythverse.ai")
    headers_b, _ = _auth_and_project(client, "media_b@mythverse.ai")

    db_session.add(
        GeneratedVideo(
            project_id=UUID(project_id),
            language="kn",
            video_type=GeneratedVideoType.SCENE_CLIP,
            aspect_ratio="16:9",
            gcs_uri="gs://mythverse-test/projects/1/clip.mp4",
            qa_status=QAStatus.PENDING,
        )
    )
    db_session.commit()

    res_a = client.get(f"/api/media/{project_id}", headers=headers_a)
    assert res_a.status_code == 200
    assert len(res_a.json()["items"]) == 1
    assert res_a.json()["items"][0]["gcs_uri"] == "gs://mythverse-test/projects/1/clip.mp4"

    res_b = client.get(f"/api/media/{project_id}", headers=headers_b)
    assert res_b.status_code == 403


def test_provider_settings_endpoint_exposes_safe_readiness_only(client: TestClient):
    headers, _ = _auth_and_project(client, "settings_user@mythverse.ai")
    res = client.get("/api/settings/providers", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["active_veo_model_id"] == "veo-3.1-fast-generate-001"
    assert "veo-3.1-fast-generate-001" in body["supported_veo_models"]
    assert "jwt_secret_key" not in body
    assert "worker_shared_secret" not in body
