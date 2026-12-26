"""Security, JWT validation, headers, and PostgreSQL schema tests."""

from fastapi.testclient import TestClient
from sqlalchemy import inspect

from tests.conftest import test_engine


def test_security_headers_are_applied(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY"
    assert res.headers["referrer-policy"] == "strict-origin-when-cross-origin"


def test_tampered_jwt_is_rejected(client: TestClient):
    res = client.get(
        "/api/projects",
        headers={"Authorization": "Bearer invalid.jwt.token"},
    )
    assert res.status_code == 401


def test_all_13_domain_tables_exist_in_postgresql():
    inspector = inspect(test_engine)
    table_names = set(inspector.get_table_names())
    expected_tables = {
        "users",
        "projects",
        "stories",
        "story_sources",
        "scenes",
        "characters",
        "character_references",
        "video_jobs",
        "generated_videos",
        "narrations",
        "subtitles",
        "publishing_jobs",
        "youtube_connections",
        "usage_records",
    }
    assert expected_tables.issubset(table_names)
