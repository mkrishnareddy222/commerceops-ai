from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.approvals import service as approval_service
from app.auth.dependencies import get_current_user
from app.db.session import get_db
from app.models.auth import User
from app.supervisor.runtime import supervisor_runtime

router = APIRouter(prefix="/api/v1/supervisor", tags=["LangGraph supervisor"])


@router.post("/run")
async def run_supervisor(
    payload: dict,
    user: User = Depends(get_current_user),
) -> dict:
    conversation_id = str(payload.get("conversation_id") or payload.get("request_id") or "default")
    raw_text = str(payload.get("text") or "")
    result = await supervisor_runtime.invoke(
        {
            "conversation_id": conversation_id,
            "user_id": user.id,
            "employee_role": user.role,
            "raw_text": raw_text,
        },
        thread_id=f"{user.id}:{conversation_id}",
    )
    return dict(result)


@router.post("/{thread_id}/checkpoint")
async def checkpoint_status(
    thread_id: str,
    user: User = Depends(get_current_user),
) -> dict:
    del user
    snapshot = await supervisor_runtime.graph.aget_state(
        config={"configurable": {"thread_id": thread_id}}
    )
    if snapshot is None:
        return {"thread_id": thread_id, "exists": False}
    return {
        "thread_id": thread_id,
        "exists": True,
        "status": snapshot.values.get("status"),
        "approval_status": snapshot.values.get("approval_status"),
        "route": snapshot.values.get("route"),
    }


@router.post("/{thread_id}/decision")
async def approval_decision(
    thread_id: str,
    payload: dict,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    decision = str(payload.get("decision") or "")
    reason = str(payload.get("reason") or "Recorded from supervisor decision endpoint")

    graph_result = supervisor_runtime_decide(thread_id, decision, user)
    if "error" in graph_result:
        raise HTTPException(status_code=403, detail=graph_result["error"])

    record = approval_service.find_pending_by_thread(db, thread_id)
    if record is None:
        return {**graph_result, "approval_recorded": False}

    try:
        approval_result = approval_service.decide(
            db,
            approval_id=record.id,
            approver=user,
            decision=decision,
            reason=reason,
        )
    except approval_service.ApprovalDecisionError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.detail,
        ) from exc

    return {**graph_result, "approval_recorded": True, "approval": approval_result}


def supervisor_runtime_decide(thread_id: str, decision: str, user: User) -> dict:
    import asyncio

    return asyncio.run(
        supervisor_runtime.decide(
            thread_id=thread_id,
            decision=decision,
            approver_role=user.role,
            approver_user_id=user.id,
        )
    )
