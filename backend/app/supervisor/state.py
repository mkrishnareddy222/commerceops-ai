from typing import TypedDict


class SupervisorState(TypedDict, total=False):
    request_id: str
    thread_id: str
    conversation_id: str
    user_id: str
    employee_role: str
    raw_text: str
    redacted_text: str
    intent: str
    route: str
    confidence: float
    retrieved_context: list[dict]
    tool_calls: list[dict]
    approval_required: bool
    approval_status: str
    approval_decision: str | None
    grounded: bool
    sources: list[dict]
    approval_id: str | None
    guardrail_events: list[dict]
    final_response: str
    trace_id: str
    status: str
    errors: list[str]
