import re
from collections.abc import Callable
from typing import Any
from uuid import uuid4

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agents.analytics.agent import analytics_agent
from app.agents.knowledge.agent import knowledge_agent
from app.agents.market.agent import market_intelligence_agent
from app.approvals import service as approval_service
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.guardrails import service as guardrail_service
from app.observability.metrics import record_routing
from app.routing.classifier import router_instance

ORDER_ID_PATTERN = re.compile(r"\bORD-[0-9]{3,}\b")
REFUND_DOLLAR_PATTERN = re.compile(
    r"\$\s?([0-9][0-9,]*(?:\.[0-9]{2})?)", re.IGNORECASE
)
REFUND_AMOUNT_WORDS_PATTERN = re.compile(
    r"\b([0-9]{2,6})\s?(?:dollars|usd)\b", re.IGNORECASE
)


def _parse_refund_cents(text: str) -> int | None:
    dollar_match = REFUND_DOLLAR_PATTERN.search(text)
    if dollar_match:
        amount = dollar_match.group(1).replace(",", "")
        try:
            return int(round(float(amount) * 100))
        except ValueError:
            return None

    word_match = REFUND_AMOUNT_WORDS_PATTERN.search(text)
    if word_match:
        return int(word_match.group(1)) * 100
    return None


class SupervisorRuntime:
    def __init__(self) -> None:
        self.checkpointer = MemorySaver()
        self.graph = self._build_graph()

    def _build_graph(self):
        from app.supervisor.state import SupervisorState

        graph = StateGraph(SupervisorState)
        graph.add_node("receive", self.receive)
        graph.add_node("guardrails", self.guardrails)
        graph.add_node("redact", self.redact)
        graph.add_node("route", self.route)
        graph.add_node("specialist", self.specialist)
        graph.add_node("approval", self.approval)
        graph.add_node("validate", self.validate)
        graph.add_node("finalize", self.finalize)

        graph.add_edge(START, "receive")
        graph.add_edge("receive", "guardrails")
        graph.add_edge("guardrails", "redact")
        graph.add_edge("redact", "route")
        graph.add_edge("route", "specialist")
        graph.add_edge("specialist", "approval")
        graph.add_conditional_edges(
            "approval",
            self.approval_condition,
            {"approval_wait": "finalize", "continue": "validate"},
        )
        graph.add_edge("validate", "finalize")
        graph.add_edge("finalize", END)

        return graph.compile(checkpointer=self.checkpointer)

    @staticmethod
    def receive(state: dict) -> dict:
        user_id = state.get("user_id", "")
        conversation_id = state.get("conversation_id", "")
        return {
            "request_id": state.get("request_id") or str(uuid4()),
            "trace_id": state.get("trace_id") or str(uuid4()),
            "thread_id": state.get("thread_id")
            or f"{user_id}:{conversation_id}",
            "status": "received",
            "errors": [],
            "guardrail_events": [],
            "tool_calls": [],
            "grounded": False,
            "sources": [],
        }

    @staticmethod
    def guardrails(state: dict) -> dict:
        evaluation = guardrail_service.evaluate_input(state.get("raw_text", ""))
        events = list(state.get("guardrail_events", []))
        events.extend(evaluation["events"])
        return {
            "guardrail_events": events,
            "status": "blocked" if evaluation["blocked"] else "guardrails_passed",
        }

    @staticmethod
    def redact(state: dict) -> dict:
        redacted = guardrail_service.redact_pii(state.get("raw_text", ""))
        events = list(state.get("guardrail_events", []))
        events.append(
            {
                "type": "pii_redaction",
                "backend": guardrail_service.integration_status()["pii"],
            }
        )
        return {"redacted_text": redacted, "guardrail_events": events}

    @staticmethod
    def route(state: dict) -> dict:
        if state.get("status") == "blocked":
            return {"intent": "blocked", "route": "blocked", "confidence": 1.0}

        result = router_instance.classify(state.get("redacted_text", ""))
        record_routing(result["intent"], result["confidence"])
        return {
            "intent": result["intent"],
            "route": result["route"],
            "confidence": result["confidence"],
        }

    @staticmethod
    def specialist(state: dict) -> dict:
        route = state.get("route", "unknown")
        tool_calls = list(state.get("tool_calls", []))

        if route == "blocked":
            return {
                "final_response": "Request blocked by input safety controls.",
                "tool_calls": tool_calls,
            }

        if route == "support":
            tool_calls.append({"tool": "support_router", "status": "prepared"})
        elif route == "knowledge":
            question = state.get("redacted_text", "")
            context = knowledge_agent.collect_context(query=question, limit=5)
            tool_calls.append(
                {
                    "tool": "rag_retrieval",
                    "status": "completed",
                    "chunk_count": len(context["sources"]),
                }
            )
            tool_calls.append(
                {
                    "tool": "graph_retrieval",
                    "status": "completed",
                    "entity_count": len(context["entities"]),
                    "relationship_count": len(context["relationships"]),
                }
            )
            retrieved_context = [
                {
                    "kind": "policy_source",
                    "document_id": source["document_id"],
                    "source_file": source["source_file"],
                    "chunk_index": source["chunk_index"],
                    "excerpt": source["content"][:200],
                }
                for source in context["sources"]
            ]
            retrieved_context.extend(
                {
                    "kind": "graph_relationship",
                    "source": relationship["source"],
                    "target": relationship["target"],
                    "type": relationship["type"],
                }
                for relationship in context["relationships"]
            )
            grounded_answer = knowledge_agent.compose_grounded_answer(context)
            sources = [
                {
                    "document_id": source["document_id"],
                    "title": source["title"],
                    "source_file": source["source_file"],
                }
                for source in context["sources"]
            ]
            return {
                "tool_calls": tool_calls,
                "retrieved_context": retrieved_context,
                "grounded": context["grounded"],
                "sources": sources,
                "final_response": (
                    grounded_answer
                    if context["grounded"]
                    else "No approved policy or enterprise graph evidence supports this request."
                ),
            }
        elif route == "analytics":
            question = state.get("redacted_text", "")
            analytics_result = analytics_agent.generate(question)
            tool_calls.append(
                {
                    "tool": "analytics_query",
                    "status": "completed"
                    if not analytics_result["refused"]
                    else "blocked",
                    "tables": analytics_result["tables"],
                }
            )
            retrieved_context = [
                {
                    "kind": "sql_query",
                    "sql": analytics_result["sql"],
                    "tables": analytics_result["tables"],
                }
            ]
            retrieved_context.extend(
                {"kind": "sql_result", "row": row}
                for row in analytics_result["rows"][:5]
            )
            return {
                "tool_calls": tool_calls,
                "retrieved_context": retrieved_context,
                "grounded": analytics_result["grounded"],
                "sources": [],
                "final_response": analytics_result["summary"],
            }
        elif route == "market_intelligence":
            question = state.get("redacted_text", "")
            market_result = market_intelligence_agent.generate(question)
            tool_calls.append(
                {
                    "tool": "market_research",
                    "status": "completed"
                    if not market_result["refused"]
                    else "blocked",
                    "finding_count": market_result["metadata"]["finding_count"],
                }
            )
            retrieved_context = [
                {"kind": "research_plan", "step": step}
                for step in market_result["research_plan"]
            ]
            retrieved_context.extend(
                {"kind": "market_finding", **finding}
                for finding in market_result["findings"]
            )
            sources = [
                {"source_label": source} for source in market_result["sources"]
            ]
            return {
                "tool_calls": tool_calls,
                "retrieved_context": retrieved_context,
                "grounded": market_result["grounded"],
                "sources": sources,
                "final_response": market_result["structured_summary"],
            }

        return {"tool_calls": tool_calls}

    @staticmethod
    def approval(state: dict) -> dict:
        text = state.get("redacted_text", "").lower()
        route = state.get("route", "unknown")
        approval_required = route == "support" and any(
            term in text for term in ("refund", "issue a refund", "process refund")
        )

        if not approval_required:
            return {
                "approval_required": False,
                "approval_status": "not_required",
                "approval_decision": None,
                "approval_id": None,
            }

        approval_id = None
        try:
            with SessionLocal() as db:
                record = approval_service.create_pending(
                    db,
                    thread_id=state.get("thread_id", ""),
                    requester_user_id=state.get("user_id", ""),
                    action="refund_request",
                    conversation_id=state.get("conversation_id"),
                    order_id=ORDER_ID_PATTERN.search(text.upper()).group(0)
                    if ORDER_ID_PATTERN.search(text.upper())
                    else None,
                    refund_cents=_parse_refund_cents(text),
                )
                approval_id = record.id
        except Exception:
            approval_id = None

        return {
            "approval_required": True,
            "approval_status": "pending",
            "approval_decision": None,
            "approval_id": approval_id,
            "status": "approval_pending",
        }

    @staticmethod
    def approval_condition(state: dict) -> str:
        if state.get("approval_status") == "pending":
            return "approval_wait"
        return "continue"

    @staticmethod
    def validate(state: dict) -> dict:
        events = list(state.get("guardrail_events", []))
        final_response = state.get("final_response", "")

        if state.get("status") == "blocked":
            events.append({"type": "output_validation", "status": "skipped"})
            return {"guardrail_events": events, "status": "blocked"}

        validation = guardrail_service.validate_output(
            final_response,
            required_nonempty=True,
        )
        events.append(
            {
                "type": "output_validation",
                "status": "passed" if validation["valid"] else "blocked",
                "reason": validation["reason"],
                "backend": validation["backend"],
            }
        )
        if validation["valid"]:
            return {"guardrail_events": events, "status": "validated"}

        events.extend(validation["events"])
        return {
            "guardrail_events": events,
            "status": "blocked",
            "final_response": (
                "Response withheld by output validation controls."
            ),
        }

    @staticmethod
    def finalize(state: dict) -> dict:
        if state.get("approval_status") == "pending":
            approval_id = state.get("approval_id")
            message = "Approval required before this request can proceed."
            if approval_id:
                message += f" Approval request {approval_id} is pending review."
            return {
                "final_response": message,
                "status": "approval_pending",
            }
        if state.get("status") == "blocked":
            return {
                "final_response": (
                    state.get("final_response")
                    or "Request blocked by input safety controls."
                ),
                "status": "blocked",
            }
        if state.get("final_response"):
            return {"status": "completed"}
        return {
            "final_response": "Request routed through the governed specialist workflow.",
            "status": "completed",
        }

    async def invoke(
        self,
        state: dict,
        thread_id: str,
        llm_callable: Callable[[str], Any] | None = None,
    ) -> dict:
        del llm_callable
        result = await self.graph.ainvoke(
            {**state, "thread_id": thread_id},
            config={"configurable": {"thread_id": thread_id}},
        )
        return result

    async def checkpoint(self, thread_id: str) -> dict:
        snapshot = await self.graph.aget_state(
            config={"configurable": {"thread_id": thread_id}}
        )
        if snapshot is None:
            return {"exists": False}
        return {
            "exists": True,
            "status": snapshot.values.get("status"),
            "approval_status": snapshot.values.get("approval_status"),
            "route": snapshot.values.get("route"),
        }

    async def decide(
        self,
        thread_id: str,
        decision: str,
        approver_role: str,
        approver_user_id: str | None = None,
    ) -> dict:
        if decision not in {"approved", "rejected"}:
            return {"error": "Decision must be approved or rejected"}
        if approver_role not in {"approver", "admin"}:
            return {"error": "Approver role required"}

        snapshot = await self.graph.aget_state(
            config={"configurable": {"thread_id": thread_id}}
        )
        requester_user_id = (
            snapshot.values.get("user_id") if snapshot is not None else None
        )
        settings = get_settings()
        if (
            approver_user_id is not None
            and requester_user_id is not None
            and approver_user_id == requester_user_id
            and not settings.allow_self_approval
        ):
            return {"error": "Requesters cannot approve their own requests"}

        await self.graph.aupdate_state(
            config={"configurable": {"thread_id": thread_id}},
            values={
                "approval_status": decision,
                "approval_decision": decision,
                "status": "approved" if decision == "approved" else "rejected",
            },
        )
        return await self.checkpoint(thread_id)


supervisor_runtime = SupervisorRuntime()
