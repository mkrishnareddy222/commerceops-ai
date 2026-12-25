from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit import ToolAuditEvent


def list_audit_events(db: Session, limit: int = 100) -> list[dict]:
    events = db.scalars(
        select(ToolAuditEvent)
        .order_by(ToolAuditEvent.created_at.desc())
        .limit(max(1, min(limit, 500)))
    ).all()

    return [
        {
            "id": event.id,
            "actor_user_id": event.actor_user_id,
            "actor_role": event.actor_role,
            "tool_name": event.tool_name,
            "action": event.action,
            "resource_id": event.resource_id,
            "allowed": event.allowed,
            "reason": event.reason,
            "details": event.details,
            "created_at": event.created_at.isoformat() if event.created_at else None,
        }
        for event in events
    ]
