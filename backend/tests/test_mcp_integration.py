from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def create_user(role: str = "employee") -> dict[str, str]:
    email = f"mcp-{uuid4()}@example.com"
    password = "StrongPassword!123"

    signup = client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": password, "display_name": "MCP User"},
    )
    assert signup.status_code == 201

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_mcp_order_and_catalog_lookup() -> None:
    headers = create_user()

    order = client.get("/api/v1/mcp/orders/ORD-1001", headers=headers)
    catalog = client.get("/api/v1/mcp/catalog/NP-APP-1001", headers=headers)

    assert order.status_code == 200
    assert order.json()["allowed"] is True
    assert order.json()["result"]["order_id"] == "ORD-1001"

    assert catalog.status_code == 200
    assert catalog.json()["allowed"] is True
    assert "internal_cost_cents" not in catalog.json()["result"]


def test_mcp_ticket_update_requires_approver_role() -> None:
    headers = create_user()

    response = client.post(
        "/api/v1/mcp/tickets/update",
        headers=headers,
        json={"ticket_id": "TKT-1001", "status": "resolved"},
    )

    assert response.status_code == 200
    assert response.json()["allowed"] is False


def test_mcp_refund_requires_approval_above_threshold() -> None:
    headers = create_user()

    response = client.post(
        "/api/v1/mcp/refund/request",
        headers=headers,
        json={"order_id": "ORD-1001", "refund_cents": 24900},
    )

    assert response.status_code == 200
    assert response.json()["approval_required"] is True
