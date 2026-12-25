from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.approval import ApprovalRequest
from app.models.audit import ToolAuditEvent
from app.models.auth import User
from app.models.enterprise import Order
from app.observability.metrics import approval_decisions_total, approval_wait_seconds

APPROVER_ROLES = {"approver", "admin"}


def to_item(record: ApprovalRequest) -> dict:
    return {
        "id": record.id,
        "thread_id": record.thread_id,
        "conversation_id": record.conversation_id,
        "requester_user_id": record.requester_user_id,
        "action": record.action,
        "order_id": record.order_id,
        "refund_cents": record.refund_cents,
        "status": record.status,
        "decided_by": record.decided_by,
        "decision_reason": record.decision_reason,
        "created_at": record.created_at,
        "decided_at": record.decided_at,
    }


def create_pending(
    db: Session,
    *,
    thread_id: str,
    requester_user_id: str,
    action: str,
    conversation_id: str | None = None,
    order_id: str | None = None,
    refund_cents: int | None = None,
) -> ApprovalRequest:
    existing = db.scalar(
        select(ApprovalRequest).where(
            ApprovalRequest.thread_id == thread_id,
            ApprovalRequest.status == "pending",
        )
    )
    if existing is not None:
        return existing

    record = ApprovalRequest(
        thread_id=thread_id,
        conversation_id=conversation_id,
        requester_user_id=requester_user_id,
        action=action,
        order_id=order_id,
        refund_cents=refund_cents,
        status="pending",
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def list_queue(db: Session) -> list[ApprovalRequest]:
    return list(
        db.scalars(
            select(ApprovalRequest)
            .where(ApprovalRequest.status == "pending")
            .order_by(ApprovalRequest.created_at.asc())
        )
    )


def list_for_user(db: Session, user_id: str) -> list[ApprovalRequest]:
    return list(
        db.scalars(
            select(ApprovalRequest)
            .where(ApprovalRequest.requester_user_id == user_id)
            .order_by(ApprovalRequest.created_at.desc())
        )
    )


def get_approval(db: Session, approval_id: str) -> ApprovalRequest | None:
    return db.get(ApprovalRequest, approval_id)


def find_pending_by_thread(db: Session, thread_id: str) -> ApprovalRequest | None:
    return db.scalar(
        select(ApprovalRequest).where(
            ApprovalRequest.thread_id == thread_id,
            ApprovalRequest.status == "pending",
        )
    )


def can_view(user: User, record: ApprovalRequest) -> bool:
    return (
        user.role in APPROVER_ROLES
        or record.requester_user_id == user.id
    )


class ApprovalDecisionError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def decide(
    db: Session,
    *,
    approval_id: str,
    approver: User,
    decision: str,
    reason: str,
) -> dict:
    record = get_approval(db, approval_id)
    if record is None:
        raise ApprovalDecisionError(404, "Approval request not found")

    if approver.role not in APPROVER_ROLES:
        raise ApprovalDecisionError(
            403,
            "Only approver or admin roles can record approval decisions",
        )

    settings = get_settings()
    if (
        approver.id == record.requester_user_id
        and not settings.allow_self_approval
    ):
        raise ApprovalDecisionError(
            403,
            "Requesters cannot approve their own requests",
        )

    if record.status != "pending":
        raise ApprovalDecisionError(
            409,
            "This approval request has already been decided",
        )

    executed = False
    if decision == "approved" and record.action == "refund_request":
        executed = _execute_refund(db, record, approver)

    record.status = decision
    record.decided_by = approver.id
    record.decision_reason = reason
    record.decided_at = datetime.now(UTC)

    if record.created_at is not None:
        try:
            wait_seconds = (record.decided_at - record.created_at).total_seconds()
            approval_wait_seconds.observe(wait_seconds)
        except Exception:  # noqa: BLE001
            pass
    approval_decisions_total.labels(decision=decision).inc()

    db.commit()
    db.refresh(record)

    return {
        "id": record.id,
        "status": record.status,
        "decided_by": record.decided_by,
        "decision_reason": record.decision_reason,
        "decided_at": record.decided_at,
        "executed": executed,
    }


def _execute_refund(
    db: Session,
    record: ApprovalRequest,
    approver: User,
) -> bool:
    order = (
        db.scalar(select(Order).where(Order.id == record.order_id))
        if record.order_id
        else None
    )
    if order is None:
        db.add(
            ToolAuditEvent(
                actor_user_id=approver.id,
                actor_role=approver.role,
                tool_name="refund_approval",
                action="write",
                resource_id=record.order_id,
                allowed=False,
                reason="Approved refund referenced an unknown order",
                details=f"approval_id={record.id}",
            )
        )
        return False

    order.approval_status = "approved_for_execution"
    db.add(
        ToolAuditEvent(
            actor_user_id=approver.id,
            actor_role=approver.role,
            tool_name="refund_approval",
            action="write",
            resource_id=order.id,
            allowed=True,
            reason="Approved refund released for execution",
            details=f"approval_id={record.id}",
        )
    )
    db.commit()
    return True
