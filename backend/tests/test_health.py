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
