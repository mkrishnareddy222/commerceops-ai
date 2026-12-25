from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.session import SessionLocal
from app.main import app
from app.models.auth import User
from app.models.enterprise import Order

client = TestClient(app)


def create_session(role: str | None = None) -> tuple[dict[str, str], str]:
    email = f"approval-{role or 'employee'}-{uuid4()}@example.com"
    password = "StrongPassword!123"

    signup = client.post(
        "/api/v1/auth/signup",
        json={
            "email": email,
            "password": password,
            "display_name": "Approval User",
        },
    )
    assert signup.status_code == 201

    if role is not None:
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == email))
            assert user is not None
            user.role = role
            db.commit()

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        assert user is not None
        return {"Authorization": f"Bearer {token}"}, user.id


def submit_refund_request(headers: dict[str, str], conversation_id: str) -> dict:
    response = client.post(
        "/api/v1/chat",
        headers=headers,
        json={
            "conversation_id": conversation_id,
            "message": "Issue a $189.00 refund for order ORD-1003",
        },
    )
    assert response.status_code == 200
    return response.json()


def test_approval_endpoints_require_authentication() -> None:
    queue = client.get("/api/v1/approvals")
    mine = client.get("/api/v1/approvals/mine")
    decision = client.post(
        "/api/v1/approvals/does-not-exist/decision",
        json={"decision": "approved", "reason": "Authorized refund"},
    )

    assert queue.status_code == 401
    assert mine.status_code == 401
    assert decision.status_code == 401


def test_employee_cannot_list_approval_queue() -> None:
    employee_headers, _ = create_session()

    response = client.get("/api/v1/approvals", headers=employee_headers)

    assert response.status_code == 403


def test_refund_chat_creates_pending_approval_and_records_decision() -> None:
    employee_headers, employee_id = create_session()
    approver_headers, approver_id = create_session(role="approver")

    conversation_id = f"refund-approval-{uuid4()}"
    chat_body = submit_refund_request(employee_headers, conversation_id)

    assert chat_body["route"] == "support"
    assert chat_body["approval_id"]
    approval_id = chat_body["approval_id"]

    mine = client.get("/api/v1/approvals/mine", headers=employee_headers)
    assert mine.status_code == 200
    mine_items = {item["id"]: item for item in mine.json()["items"]}
    assert approval_id in mine_items
    item = mine_items[approval_id]
    assert item["status"] == "pending"
    assert item["requester_user_id"] == employee_id
    assert item["action"] == "refund_request"
    assert item["order_id"] == "ORD-1003"
    assert item["refund_cents"] == 18900
    assert item["decided_by"] is None
    assert item["decision_reason"] is None

    queue = client.get("/api/v1/approvals", headers=approver_headers)
    assert queue.status_code == 200
    assert approval_id in {entry["id"] for entry in queue.json()["items"]}

    detail = client.get(
        f"/api/v1/approvals/{approval_id}",
        headers=employee_headers,
    )
    assert detail.status_code == 200

    employee_decision = client.post(
        f"/api/v1/approvals/{approval_id}/decision",
        headers=employee_headers,
        json={"decision": "approved", "reason": "Employee tries to approve"},
    )
    assert employee_decision.status_code == 403

    approver_decision = client.post(
        f"/api/v1/approvals/{approval_id}/decision",
        headers=approver_headers,
        json={"decision": "approved", "reason": "Refund matches approved return"},
    )
    assert approver_decision.status_code == 200
    decision_body = approver_decision.json()
    assert decision_body["status"] == "approved"
    assert decision_body["decided_by"] == approver_id
    assert decision_body["executed"] is True
    assert decision_body["decision_reason"] == "Refund matches approved return"
    assert decision_body["decided_at"]

    with SessionLocal() as db:
        order = db.scalar(select(Order).where(Order.id == "ORD-1003"))
        assert order is not None
        assert order.approval_status == "approved_for_execution"

    mine_after = client.get("/api/v1/approvals/mine", headers=employee_headers)
    items_after = {entry["id"]: entry for entry in mine_after.json()["items"]}
    decided = items_after[approval_id]
    assert decided["status"] == "approved"
    assert decided["decided_by"] == approver_id
    assert decided["decision_reason"] == "Refund matches approved return"
    assert decided["decided_at"] is not None

    repeat_decision = client.post(
        f"/api/v1/approvals/{approval_id}/decision",
        headers=approver_headers,
        json={"decision": "rejected", "reason": "Duplicate decision attempt"},
    )
    assert repeat_decision.status_code == 409


def test_requester_cannot_self_approve_even_with_approver_role() -> None:
    dual_headers, _ = create_session(role="approver")

    conversation_id = f"self-approval-{uuid4()}"
    chat_body = submit_refund_request(dual_headers, conversation_id)
    approval_id = chat_body["approval_id"]
    assert approval_id

    self_decision = client.post(
        f"/api/v1/approvals/{approval_id}/decision",
        headers=dual_headers,
        json={"decision": "approved", "reason": "Requester approves own refund"},
    )

    assert self_decision.status_code == 403
    assert "own requests" in self_decision.json()["detail"]

    mine = client.get("/api/v1/approvals/mine", headers=dual_headers)
    items = {entry["id"]: entry for entry in mine.json()["items"]}
    assert items[approval_id]["status"] == "pending"


def test_decision_requires_reason_and_valid_choice() -> None:
    employee_headers, _ = create_session()
    approver_headers, _ = create_session(role="approver")

    with SessionLocal() as db:
        order = db.scalar(select(Order).where(Order.id == "ORD-1003"))
        assert order is not None
        order.approval_status = "not_required"
        db.commit()

    conversation_id = f"invalid-decision-{uuid4()}"
    chat_body = submit_refund_request(employee_headers, conversation_id)
    approval_id = chat_body["approval_id"]

    invalid_choice = client.post(
        f"/api/v1/approvals/{approval_id}/decision",
        headers=approver_headers,
        json={"decision": "maybe", "reason": "Invalid decision value"},
    )
    assert invalid_choice.status_code == 422

    short_reason = client.post(
        f"/api/v1/approvals/{approval_id}/decision",
        headers=approver_headers,
        json={"decision": "rejected", "reason": "no"},
    )
    assert short_reason.status_code == 422

    rejection = client.post(
        f"/api/v1/approvals/{approval_id}/decision",
        headers=approver_headers,
        json={"decision": "rejected", "reason": "Refund exceeds policy window"},
    )
    assert rejection.status_code == 200
    assert rejection.json()["status"] == "rejected"
    assert rejection.json()["executed"] is False

    with SessionLocal() as db:
        order = db.scalar(select(Order).where(Order.id == "ORD-1003"))
        assert order is not None
        assert order.approval_status == "not_required"


def test_missing_approval_returns_404_for_approver() -> None:
    approver_headers, _ = create_session(role="approver")

    response = client.post(
        "/api/v1/approvals/missing-id/decision",
        headers=approver_headers,
        json={"decision": "approved", "reason": "Nothing to approve"},
    )

    assert response.status_code == 404
