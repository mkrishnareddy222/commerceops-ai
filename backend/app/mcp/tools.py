from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit import ToolAuditEvent
from app.models.auth import User
from app.models.enterprise import Order, OrderItem, Product, SupportTicket
from app.observability.metrics import record_mcp_call


class MCPToolRegistry:
    def _audit(
        self,
        db: Session,
        user: User,
        tool_name: str,
        action: str,
        resource_id: str | None,
        allowed: bool,
        reason: str,
        details: str | None = None,
    ) -> None:
        db.add(
            ToolAuditEvent(
                actor_user_id=user.id,
                actor_role=user.role,
                tool_name=tool_name,
                action=action,
                resource_id=resource_id,
                allowed=allowed,
                reason=reason,
                details=details,
            )
        )
        db.commit()
        record_mcp_call(tool_name, action, allowed)

    def lookup_order(self, db: Session, user: User, order_id: str) -> dict:
        order = db.scalar(select(Order).where(Order.id == order_id))
        allowed = order is not None
        self._audit(
            db,
            user,
            "order_lookup",
            "read",
            order_id,
            allowed,
            "Authorized order lookup" if allowed else "Order not found",
        )
        if order is None:
            return {"tool": "order_lookup", "allowed": False, "reason": "Order not found"}

        items = db.scalars(
            select(OrderItem).where(OrderItem.order_id == order.id)
        ).all()
        return {
            "tool": "order_lookup",
            "allowed": True,
            "result": {
                "order_id": order.id,
                "status": order.status,
                "approval_status": order.approval_status,
                "total_cents": order.total_cents,
                "created_on": str(order.created_on),
                "item_count": sum(item.quantity for item in items),
            },
        }

    def lookup_catalog(self, db: Session, user: User, sku: str) -> dict:
        product = db.scalar(select(Product).where(Product.sku == sku))
        allowed = product is not None
        self._audit(
            db,
            user,
            "catalog_lookup",
            "read",
            sku,
            allowed,
            "Authorized catalog lookup" if allowed else "SKU not found",
        )
        if product is None:
            return {"tool": "catalog_lookup", "allowed": False, "reason": "SKU not found"}

        return {
            "tool": "catalog_lookup",
            "allowed": True,
            "result": {
                "sku": product.sku,
                "name": product.name,
                "category": product.category,
                "unit_price_cents": product.unit_price_cents,
                "active": product.active,
            },
        }

    def lookup_ticket(self, db: Session, user: User, ticket_id: str) -> dict:
        ticket = db.scalar(select(SupportTicket).where(SupportTicket.id == ticket_id))
        allowed = ticket is not None
        self._audit(
            db,
            user,
            "ticket_lookup",
            "read",
            ticket_id,
            allowed,
            "Authorized ticket lookup" if allowed else "Ticket not found",
        )
        if ticket is None:
            return {"tool": "ticket_lookup", "allowed": False, "reason": "Ticket not found"}

        return {
            "tool": "ticket_lookup",
            "allowed": True,
            "result": {
                "ticket_id": ticket.id,
                "subject": ticket.subject,
                "status": ticket.status,
            },
        }

    def update_ticket(
        self,
        db: Session,
        user: User,
        ticket_id: str,
        status: str,
    ) -> dict:
        if user.role not in {"approver", "admin"}:
            self._audit(
                db,
                user,
                "ticket_update",
                "write",
                ticket_id,
                False,
                "Role not authorized for ticket updates",
            )
            return {
                "tool": "ticket_update",
                "allowed": False,
                "reason": "Ticket updates require approver or admin role",
            }

        ticket = db.scalar(select(SupportTicket).where(SupportTicket.id == ticket_id))
        if ticket is None:
            self._audit(
                db,
                user,
                "ticket_update",
                "write",
                ticket_id,
                False,
                "Ticket not found",
            )
            return {"tool": "ticket_update", "allowed": False, "reason": "Ticket not found"}

        ticket.status = status
        db.commit()
        db.refresh(ticket)
        self._audit(
            db,
            user,
            "ticket_update",
            "write",
            ticket_id,
            True,
            "Authorized ticket update",
            f"status={status}",
        )
        return {
            "tool": "ticket_update",
            "allowed": True,
            "result": {"ticket_id": ticket.id, "status": ticket.status},
        }

    def request_refund(
        self,
        db: Session,
        user: User,
        order_id: str,
        refund_cents: int,
    ) -> dict:
        order = db.scalar(select(Order).where(Order.id == order_id))
        if order is None:
            self._audit(
                db,
                user,
                "refund_request",
                "write",
                order_id,
                False,
                "Order not found",
            )
            return {"tool": "refund_request", "allowed": False, "reason": "Order not found"}

        requires_approval = refund_cents > 20000 or order.approval_status == "pending"
        if requires_approval:
            order.approval_status = "pending"
            db.commit()
            self._audit(
                db,
                user,
                "refund_request",
                "approval",
                order_id,
                True,
                "Refund requires role-aware approval",
            )
            return {
                "tool": "refund_request",
                "allowed": True,
                "approval_required": True,
                "result": {
                    "order_id": order_id,
                    "refund_cents": refund_cents,
                    "approval_status": "pending",
                },
            }

        self._audit(
            db,
            user,
            "refund_request",
            "write",
            order_id,
            True,
            "Refund within approved threshold",
        )
        return {
            "tool": "refund_request",
            "allowed": True,
            "approval_required": False,
            "result": {
                "order_id": order_id,
                "refund_cents": refund_cents,
                "approval_status": "approved_for_execution",
            },
        }


mcp_tools = MCPToolRegistry()
