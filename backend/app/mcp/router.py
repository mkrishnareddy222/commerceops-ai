from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.db.session import get_db
from app.mcp.audit import list_audit_events
from app.mcp.schemas import MCPToolResponse, RefundRequest, TicketUpdateRequest
from app.mcp.tools import mcp_tools
from app.models.auth import User

router = APIRouter(prefix="/api/v1/mcp", tags=["MCP support tools"])


@router.get("/orders/{order_id}", response_model=MCPToolResponse)
def lookup_order(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MCPToolResponse:
    return MCPToolResponse(**mcp_tools.lookup_order(db, user, order_id))


@router.get("/catalog/{sku}", response_model=MCPToolResponse)
def lookup_catalog(
    sku: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MCPToolResponse:
    return MCPToolResponse(**mcp_tools.lookup_catalog(db, user, sku))


@router.get("/tickets/{ticket_id}", response_model=MCPToolResponse)
def lookup_ticket(
    ticket_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MCPToolResponse:
    return MCPToolResponse(**mcp_tools.lookup_ticket(db, user, ticket_id))


@router.post("/tickets/update", response_model=MCPToolResponse)
def update_ticket(
    request: TicketUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MCPToolResponse:
    return MCPToolResponse(
        **mcp_tools.update_ticket(
            db,
            user,
            request.ticket_id,
            request.status,
        )
    )


@router.post("/refund/request", response_model=MCPToolResponse)
def request_refund(
    request: RefundRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MCPToolResponse:
    return MCPToolResponse(
        **mcp_tools.request_refund(
            db,
            user,
            request.order_id,
            request.refund_cents,
        )
    )


@router.get("/audit")
def audit_events(
    limit: int = 100,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if user.role not in {"approver", "admin"}:
        raise HTTPException(status_code=403, detail="Audit access requires approver or admin role")
    return {"events": list_audit_events(db, limit)}
