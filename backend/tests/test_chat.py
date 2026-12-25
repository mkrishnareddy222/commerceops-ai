from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def create_employee_session() -> dict[str, str]:
    email = f"chat-{uuid4()}@example.com"
    password = "StrongPassword!123"

    signup = client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": password, "display_name": "Chat User"},
    )
    assert signup.status_code == 201

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_chat_history_requires_authentication() -> None:
    response = client.get("/api/v1/chat/test-history/history")
    assert response.status_code == 401


def test_authenticated_history_starts_empty() -> None:
    headers = create_employee_session()
    response = client.get(
        "/api/v1/chat/test-history/history",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["messages"] == []


def test_compact_empty_history() -> None:
    headers = create_employee_session()
    response = client.post(
        "/api/v1/chat",
        headers=headers,
        json={"conversation_id": "test-empty", "message": "/compact"},
    )

    assert response.status_code == 200
    assert response.json()["compacted"] is True
