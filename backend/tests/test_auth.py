"""Automated tests for registration, login, and protected /api/auth/me route."""

from fastapi.testclient import TestClient


def test_register_login_and_me_flow(client: TestClient):
    register_res = client.post(
        "/api/auth/register",
        json={
            "email": "arjun@mythverse.ai",
            "full_name": "Arjun Sharma",
            "password": "StrongPassword123!",
        },
    )
    assert register_res.status_code == 201
    reg_data = register_res.json()
    assert reg_data["access_token"]
    assert reg_data["user"]["email"] == "arjun@mythverse.ai"
    assert reg_data["user"]["role"] == "creator"

    # Duplicate registration must return 409 Conflict
    dup_res = client.post(
        "/api/auth/register",
        json={
            "email": "arjun@mythverse.ai",
            "full_name": "Arjun Duplicate",
            "password": "StrongPassword123!",
        },
    )
    assert dup_res.status_code == 409

    # Login with valid credentials
    login_res = client.post(
        "/api/auth/login",
        json={"email": "arjun@mythverse.ai", "password": "StrongPassword123!"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "arjun@mythverse.ai", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    # Current user endpoint requires Bearer token
    unauth_me = client.get("/api/auth/me")
    assert unauth_me.status_code == 401

    me_res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["full_name"] == "Arjun Sharma"
