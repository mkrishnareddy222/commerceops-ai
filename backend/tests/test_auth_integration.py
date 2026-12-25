from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_signup_login_me_logout_and_role_integration() -> None:
    email = f"employee-{uuid4()}@example.com"
    password = "StrongPassword!123"

    signup = client.post(
        "/api/v1/auth/signup",
        json={
            "email": email,
            "password": password,
            "display_name": "Test Employee",
        },
    )
    assert signup.status_code == 201
    assert signup.json()["role"] == "employee"

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    tokens = login.json()

    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == email

    forbidden = client.get("/api/v1/auth/approver-check", headers=headers)
    assert forbidden.status_code == 403

    refresh = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refresh.status_code == 200

    logout = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": refresh.json()["refresh_token"]},
    )
    assert logout.status_code == 204


def test_duplicate_signup_is_rejected() -> None:
    email = f"duplicate-{uuid4()}@example.com"

    first = client.post(
        "/api/v1/auth/signup",
        json={
            "email": email,
            "password": "StrongPassword!123",
            "display_name": "Duplicate User",
        },
    )
    second = client.post(
        "/api/v1/auth/signup",
        json={
            "email": email,
            "password": "AnotherPassword!123",
            "display_name": "Duplicate User",
        },
    )

    assert first.status_code == 201
    assert second.status_code == 409


def test_invalid_login_is_rejected() -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": f"missing-{uuid4()}@example.com",
            "password": "WrongPassword!123",
        },
    )

    assert response.status_code == 401
