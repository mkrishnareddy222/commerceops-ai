from pydantic import BaseModel, Field


class MCPToolResponse(BaseModel):
    tool: str
    allowed: bool
    result: dict | None = None
    reason: str | None = None
    approval_required: bool = False


class TicketUpdateRequest(BaseModel):
    ticket_id: str = Field(min_length=1, max_length=100)
    status: str = Field(min_length=1, max_length=40)


class RefundRequest(BaseModel):
    order_id: str = Field(min_length=1, max_length=100)
    refund_cents: int = Field(gt=0, le=10000000)
