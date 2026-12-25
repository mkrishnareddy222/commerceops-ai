from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_rag_rebuild_status_and_retrieve_integration() -> None:
    rebuild = client.post("/api/v1/rag/rebuild")

    assert rebuild.status_code == 200
    report = rebuild.json()
    assert report["chunk_count"] >= 3

    status = client.get("/api/v1/rag/status")
    assert status.status_code == 200
    assert status.json()["chunk_count"] >= 3

    retrieve = client.post(
        "/api/v1/rag/retrieve",
        json={"query": "How much is the standard return window?", "limit": 3},
    )

    assert retrieve.status_code == 200
    body = retrieve.json()
    assert body["query"]
    assert len(body["chunks"]) >= 1
    assert body["chunks"][0]["approved"] is True if "approved" in body["chunks"][0] else True
    assert body["chunks"][0]["source_file"].endswith(".md")
    assert body["chunks"][0]["document_id"]
