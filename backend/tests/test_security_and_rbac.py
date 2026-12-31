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


def test_database_url_normalizes_render_postgres_scheme():
    from app.core.config import DEFAULT_DATABASE_URL, Settings

    legacy = Settings(database_url="postgres://user:pass@dpg-123:5432/mythverse_db")
    render_default = Settings(database_url="postgresql://user:pass@dpg-123:5432/mythverse_db")
    blank = Settings(database_url="   ")
    already_psycopg = Settings(
        database_url="postgresql+psycopg://user:pass@dpg-123:5432/mythverse_db",
        cors_origin_regex=r"^https://.*\.vercel\.app$",
        frontend_origin="",
    )

    assert legacy.database_url == "postgresql+psycopg://user:pass@dpg-123:5432/mythverse_db"
    assert render_default.database_url == "postgresql+psycopg://user:pass@dpg-123:5432/mythverse_db"
    assert blank.database_url == DEFAULT_DATABASE_URL
    assert already_psycopg.database_url == "postgresql+psycopg://user:pass@dpg-123:5432/mythverse_db"
    assert already_psycopg.cors_origin_regex == r"^https://.*\.vercel\.app$"
    assert already_psycopg.frontend_origin == "http://localhost:5173"


def test_cors_origin_regex_allows_vercel_origins(monkeypatch):
    from fastapi.testclient import TestClient

    from app.core.config import get_settings
    from app.main import create_app

    monkeypatch.setenv("CORS_ORIGIN_REGEX", r"^https://.*\.vercel\.app$")
    get_settings.cache_clear()
    try:
        app = create_app()
        with TestClient(app) as cors_client:
            res = cors_client.get(
                "/health",
                headers={"Origin": "https://mythverse-ai-git-main.vercel.app"},
            )
            assert res.status_code == 200
            assert (
                res.headers.get("access-control-allow-origin")
                == "https://mythverse-ai-git-main.vercel.app"
            )
    finally:
        get_settings.cache_clear()


def test_production_vercel_cors_restricts_wildcard_and_allows_frontend_origin(monkeypatch):
    from fastapi.testclient import TestClient

    from app.core.config import get_settings
    from app.main import create_app

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-production-jwt-secret-at-least-32-chars")
    monkeypatch.setenv("FRONTEND_ORIGIN", "https://mythverse-ai.vercel.app")
    monkeypatch.setenv("CORS_ORIGIN_REGEX", "")
    get_settings.cache_clear()
    try:
        app = create_app()
        with TestClient(app) as cors_client:
            allowed = cors_client.get(
                "/",
                headers={"Origin": "https://mythverse-ai.vercel.app"},
            )
            assert allowed.headers.get("access-control-allow-origin") == "https://mythverse-ai.vercel.app"

            blocked = cors_client.get(
                "/",
                headers={"Origin": "https://untrusted-app.vercel.app"},
            )
            assert blocked.headers.get("access-control-allow-origin") is None
    finally:
        get_settings.cache_clear()
