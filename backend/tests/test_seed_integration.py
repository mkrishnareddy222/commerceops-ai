from fastapi.testclient import TestClient

from app.main import app
from scripts.seed_data import seed_database

client = TestClient(app)


def test_seed_and_preflight_integration() -> None:
    counts = seed_database(reset=False)

    assert counts["customers"] >= 3
    assert counts["products"] >= 3
    assert counts["orders"] >= 3
    assert counts["policies"] >= 3

    response = client.get("/api/v1/seed/status")

    assert response.status_code == 200
    report = response.json()
    assert report["ready"] is True
    assert report["counts"]["customers"] >= 3
    assert report["counts"]["policies"] >= 3
