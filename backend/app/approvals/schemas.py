from datetime import datetime

from pydantic import BaseModel, Field


class ApprovalItem(BaseModel):
    id: str
    thread_id: str
    conversation_id: str | None = None
    requester_user_id: str
    action: str
    order_id: str | None = None
    refund_cents: int | None = None
    status: str
    decided_by: str | None = None
    decision_reason: str | None = None
    created_at: datetime | None = None
    decided_at: datetime | None = None


class ApprovalListResponse(BaseModel):
    items: list[ApprovalItem] = Field(default_factory=list)


class ApprovalDecisionRequest(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")
    reason: str = Field(min_length=3, max_length=500)


class ApprovalDecisionResponse(BaseModel):
    id: str
    status: str
    decided_by: str
    decision_reason: str
    decided_at: datetime
    executed: bool
