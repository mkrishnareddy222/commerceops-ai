"""Operational report (Task 17).

Aggregates live database counts for routing decisions, guardrail events,
approval statistics, and retrieval health into a single report.
No credential values, internal costs, or PII are included.
"""

from __future__ import annotations

from app.db.session import SessionLocal
from app.graphrag.service import GraphRAGService
from app.models.approval import ApprovalRequest
from app.models.audit import ToolAuditEvent
from app.models.auth import User
from app.rag.service import PolicyRAGService
from app.routing.classifier import router_instance


def build_report() -> dict:
    """Return an operational health and metrics snapshot."""
    db_counts: dict[str, int | str] = {}
    approval_stats: dict[str, int] = {}
    audit_stats: dict[str, int] = {}

    try:
        with SessionLocal() as db:
            db_counts["total_users"] = db.query(User).count()
            db_counts["active_users"] = db.query(User).filter(User.is_active.is_(True)).count()

            for status in ("pending", "approved", "rejected"):
                approval_stats[status] = (
                    db.query(ApprovalRequest)
                    .filter(ApprovalRequest.status == status)
                    .count()
                )

            for tool in ("order_lookup", "catalog_lookup", "ticket_lookup",
                         "ticket_update", "refund_request", "refund_approval"):
                audit_stats[tool] = (
                    db.query(ToolAuditEvent)
                    .filter(ToolAuditEvent.tool_name == tool)
                    .count()
                )
    except Exception:  # noqa: BLE001
        db_counts["error"] = "database_unavailable"

    # RAG health
    try:
        rag = PolicyRAGService()
        rag_status = rag.status()
    except Exception:  # noqa: BLE001
        rag_status = {"error": "chroma_unavailable"}

    # GraphRAG health
    try:
        graph = GraphRAGService()
        graph_status = graph.status()
    except Exception:  # noqa: BLE001
        graph_status = {"error": "graph_unavailable"}

    # Routing assets
    routing_info = {
        "classifier": "deterministic-keyword-and-token-overlap",
        "supported_routes": ["support", "knowledge", "analytics", "market_intelligence", "blocked", "unknown"],
        "example_count": sum(len(v) for v in router_instance.examples.values()),
        "intent_count": len(router_instance.examples),
        "confidence_threshold": 0.45,
    }

    return {
        "report": "operational_snapshot",
        "database": db_counts,
        "approvals": approval_stats,
        "mcp_audit_counts": audit_stats,
        "rag": rag_status,
        "graphrag": graph_status,
        "routing": routing_info,
        "observability_note": (
            "Live Prometheus counters available at /metrics. "
            "Phoenix traces at PHOENIX_COLLECTOR_ENDPOINT when configured. "
            "LangSmith traces at LANGSMITH_PROJECT when LANGSMITH_API_KEY is set."
        ),
    }
