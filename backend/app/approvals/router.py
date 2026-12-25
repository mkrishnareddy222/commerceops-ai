from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.approvals.schemas import (
    ApprovalDecisionRequest,
    ApprovalDecisionResponse,
    ApprovalItem,
    ApprovalListResponse,
)
from app.approvals.service import (
    ApprovalDecisionError,
    can_view,
    decide,
    get_approval,
    list_for_user,
    list_queue,
    to_item,
)
from app.auth.dependencies import get_current_user, require_roles
from app.db.session import get_db
from app.models.auth import User

router = APIRouter(prefix="/api/v1/approvals", tags=["human approvals"])


@router.get("", response_model=ApprovalListResponse)
def queue(
    user: User = Depends(require_roles("approver", "admin")),
    db: Session = Depends(get_db),
) -> ApprovalListResponse:
    del user
    items = [ApprovalItem(**to_item(record)) for record in list_queue(db)]
    return ApprovalListResponse(items=items)


@router.get("/mine", response_model=ApprovalListResponse)
def mine(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApprovalListResponse:
    items = [ApprovalItem(**to_item(record)) for record in list_for_user(db, user.id)]
    return ApprovalListResponse(items=items)


@router.get("/{approval_id}", response_model=ApprovalItem)
def detail(
    approval_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApprovalItem:
    record = get_approval(db, approval_id)
    if record is None or not can_view(user, record):
        raise HTTPException(status_code=404, detail="Approval request not found")
    return ApprovalItem(**to_item(record))


@router.post("/{approval_id}/decision", response_model=ApprovalDecisionResponse)
def decision(
    approval_id: str,
    request: ApprovalDecisionRequest,
    user: User = Depends(require_roles("approver", "admin")),
    db: Session = Depends(get_db),
) -> ApprovalDecisionResponse:
    try:
        result = decide(
            db,
            approval_id=approval_id,
            approver=user,
            decision=request.decision,
            reason=request.reason,
        )
    except ApprovalDecisionError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.detail,
        ) from exc
    return ApprovalDecisionResponse(**result)
