from sqlalchemy.orm import Session

from app.mcp.tools import mcp_tools
from app.models.auth import User


class SupportAgentOrchestrator:
    """Narrow support orchestration compatible with future CrewAI crews."""

    def lookup_order(self, db: Session, user: User, order_id: str) -> dict:
        return mcp_tools.lookup_order(db, user, order_id)

    def lookup_catalog(self, db: Session, user: User, sku: str) -> dict:
        return mcp_tools.lookup_catalog(db, user, sku)

    def lookup_ticket(self, db: Session, user: User, ticket_id: str) -> dict:
        return mcp_tools.lookup_ticket(db, user, ticket_id)

    def update_ticket(
        self,
        db: Session,
        user: User,
        ticket_id: str,
        status: str,
    ) -> dict:
        return mcp_tools.update_ticket(db, user, ticket_id, status)

    def request_refund(
        self,
        db: Session,
        user: User,
        order_id: str,
        refund_cents: int,
    ) -> dict:
        return mcp_tools.request_refund(db, user, order_id, refund_cents)


support_agent = SupportAgentOrchestrator()
