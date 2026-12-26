"""Automated tests for mythology project CRUD and cross-user isolation."""

from fastapi.testclient import TestClient


def _register_and_headers(client: TestClient, email: str, name: str) -> dict[str, str]:
    res = client.post(
        "/api/auth/register",
        json={"email": email, "full_name": name, "password": "SecurePassword123!"},
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_project_crud_and_user_isolation(client: TestClient):
    headers_a = _register_and_headers(client, "creator_a@mythverse.ai", "Creator A")
    headers_b = _register_and_headers(client, "creator_b@mythverse.ai", "Creator B")

    # Create project as Creator A
    create_res = client.post(
        "/api/projects",
        headers=headers_a,
        json={
            "title": "Karna and the Kavacha Kundala",
            "topic_category": "mahabharata",
            "topic_query": "Explore Karna's vow of charity and Indra's test before Kurukshetra.",
            "description": "Cinematic retelling anchored in Vyasa Mahabharata.",
            "primary_language": "en",
            "target_languages": ["hi", "kn"],
            "video_format": "youtube_shorts_9_16",
            "target_duration_seconds": 60,
            "cost_limit_usd": 12.5,
        },
    )
    assert create_res.status_code == 201
    project = create_res.json()
    project_id = project["id"]
    assert project["status"] == "draft"
    assert project["current_step"] == 1
    # Primary language automatically preserved at the front of target_languages
    assert project["target_languages"] == ["en", "hi", "kn"]

    # List projects for Creator A
    list_a = client.get("/api/projects", headers=headers_a)
    assert list_a.status_code == 200
    assert list_a.json()["summary"]["total_projects"] == 1
    assert len(list_a.json()["projects"]) == 1

    # Creator B must see 0 projects and be forbidden from accessing Creator A's project
    list_b = client.get("/api/projects", headers=headers_b)
    assert list_b.status_code == 200
    assert list_b.json()["summary"]["total_projects"] == 0

    forbidden_get = client.get(f"/api/projects/{project_id}", headers=headers_b)
    assert forbidden_get.status_code == 403

    # Creator A fetches detail and verifies counts
    detail_res = client.get(f"/api/projects/{project_id}", headers=headers_a)
    assert detail_res.status_code == 200
    assert detail_res.json()["counts"]["stories"] == 0
    assert detail_res.json()["counts"]["video_jobs"] == 0

    # Creator A updates project
    patch_res = client.patch(
        f"/api/projects/{project_id}",
        headers=headers_a,
        json={"title": "Karna: The Armour of Dharma", "target_duration_seconds": 75},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["title"] == "Karna: The Armour of Dharma"
    assert patch_res.json()["target_duration_seconds"] == 75

    # Creator A deletes project
    del_res = client.delete(f"/api/projects/{project_id}", headers=headers_a)
    assert del_res.status_code == 204

    not_found_res = client.get(f"/api/projects/{project_id}", headers=headers_a)
    assert not_found_res.status_code == 404


def test_project_validation_rejects_short_title_and_invalid_category(client: TestClient):
    headers = _register_and_headers(client, "validator@mythverse.ai", "Validator")
    res = client.post(
        "/api/projects",
        headers=headers,
        json={
            "title": "Hi",
            "topic_category": "unknown_myth",
            "topic_query": "short",
        },
    )
    assert res.status_code == 422
