"""Automated tests for /health and /api/health endpoints."""

from fastapi.testclient import TestClient


def test_root_health_returns_healthy_postgres_status(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "healthy"
    assert payload["database"] == "connected"
    assert payload["phase"] == 6
    assert payload["checks"]["postgres"] is True
    assert payload["checks"]["cloud_tasks"] is False
    assert payload["checks"]["veo_ready"] is False
    assert isinstance(payload["checks"]["youtube_oauth"], bool)
    assert payload["veo_model_id"] == "veo-3.1-fast-generate-001"


def test_api_health_alias_returns_same_contract(client: TestClient):
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "healthy"
    assert payload["database"] == "connected"


def test_root_status_endpoint_returns_service_metadata(client: TestClient):
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "MYTHVERSE AI"
    assert payload["health"] == "/health"
    assert payload["docs"] == "/docs"


def test_gcs_local_root_uses_tmp_in_vercel_serverless(monkeypatch):
    from app.core.config import Settings
    from app.services.gcs_service import GCSStorageService

    monkeypatch.setenv("VERCEL", "1")
    svc = GCSStorageService(Settings(local_media_dir=""))
    assert svc.local_root.as_posix() == "/tmp/mythverse_media"
