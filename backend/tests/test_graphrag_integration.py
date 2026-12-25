from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_graphrag_rebuild_status_and_query_integration() -> None:
    rebuild = client.post("/api/v1/graphrag/rebuild")

    assert rebuild.status_code == 200
    report = rebuild.json()
    assert report["node_count"] >= 10
    assert report["edge_count"] >= 10

    status = client.get("/api/v1/graphrag/status")
    assert status.status_code == 200
    assert status.json()["persisted"] is True

    query = client.post(
        "/api/v1/graphrag/query",
        json={"entity": "ORD-1001", "depth": 2},
    )

    assert query.status_code == 200
    body = query.json()
    assert body["entity"] == "ORD-1001"
    assert len(body["entities"]) >= 1
    assert any(
        relationship["source"].startswith("order:")
        or relationship["target"].startswith("order:")
        for relationship in body["relationships"]
    )
