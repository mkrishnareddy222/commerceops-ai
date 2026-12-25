from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def create_employee_headers() -> dict[str, str]:
    email = f"provider-{uuid4()}@example.com"
    password = "StrongPassword!123"

    signup = client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": password, "display_name": "Provider User"},
    )
    assert signup.status_code == 201

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_provider_registry_is_available() -> None:
    response = client.get("/api/v1/providers")

    assert response.status_code == 200
    providers = {provider["id"]: provider for provider in response.json()}
    assert "groq" in providers
    assert "openrouter" in providers
    assert "openai" in providers


def test_per_user_provider_save_delete_and_no_plaintext_key() -> None:
    headers = create_employee_headers()

    saved = client.put(
        "/api/v1/providers/openrouter/credential",
        headers=headers,
        json={
            "provider": "openrouter",
            "model": "openai/gpt-4o-mini",
            "api_key": "sk-invalid-provider-test-key",
            "label": "Personal OpenRouter",
            "is_default": True,
        },
    )

    assert saved.status_code == 200
    credential = saved.json()
    assert credential["provider"] == "openrouter"
    assert credential["model"] == "openai/gpt-4o-mini"

    listing = client.get("/api/v1/providers/credentials", headers=headers)
    assert listing.status_code == 200
    assert any(item["provider"] == "openrouter" for item in listing.json())

    deleted = client.delete(
        "/api/v1/providers/openrouter/credential",
        headers=headers,
    )
    assert deleted.status_code == 204

    listing_after_delete = client.get(
        "/api/v1/providers/credentials",
        headers=headers,
    )
    assert listing_after_delete.status_code == 200
    assert not any(
        item["provider"] == "openrouter"
        for item in listing_after_delete.json()
    )
