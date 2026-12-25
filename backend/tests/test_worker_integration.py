from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def create_employee_headers() -> dict[str, str]:
    from uuid import uuid4

    email = f"worker-{uuid4()}@example.com"
    password = "StrongPassword!123"

    signup = client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": password, "display_name": "Worker User"},
    )
    assert signup.status_code == 201

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_submit_and_status_health_job() -> None:
    headers = create_employee_headers()

    submitted = client.post(
        "/api/v1/jobs",
        headers=headers,
        json={"job_type": "health_check", "conversation_id": None},
    )

    assert submitted.status_code == 200
    job = submitted.json()
    assert job["status"] == "queued"
    assert job["backend"] in {"redis", "memory"}

    status_response = client.get(
        f"/api/v1/jobs/{job['job_id']}",
        headers=headers,
    )
    assert status_response.status_code == 200
    assert status_response.json()["status"] in {"queued", "running", "completed"}


def test_job_requires_authentication() -> None:
    response = client.post(
        "/api/v1/jobs",
        json={"job_type": "health_check", "conversation_id": None},
    )

    assert response.status_code == 401
