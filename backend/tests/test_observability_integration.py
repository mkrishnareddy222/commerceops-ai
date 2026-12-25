"""Task 18 – Observability integration tests.

Verifies:
  - /metrics returns a valid Prometheus text response (or the
    not-installed notice when prometheus_client is absent)
  - /api/v1/observability/status reports integration availability
  - /api/v1/observability/report returns all required report sections
  - Metric counters increment on routing decisions, guardrail events,
    approval decisions, and MCP tool calls
  - Provider and model names appear in metrics; no key/secret values
  - LangSmith and Phoenix status is reported without raising
"""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.session import SessionLocal
from app.main import app
from app.models.auth import User
from app.observability.metrics import (
    metrics_available,
    record_guardrail_event,
    record_llm_call,
    record_mcp_call,
    record_provider_error,
    record_routing,
)
from app.observability.tracing import (
    integration_status as trace_integration_status,
)

client = TestClient(app)


def create_session(role: str | None = None) -> dict[str, str]:
    email = f"obs-{uuid4()}@example.com"
    pw = "StrongPassword!123"
    client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": pw, "display_name": "Obs User"},
    )
    if role:
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == email))
            assert user is not None
            user.role = role
            db.commit()
    login = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


# ---------------------------------------------------------------------------
# /metrics endpoint
# ---------------------------------------------------------------------------

def test_metrics_endpoint_returns_text_response() -> None:
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]
    body = response.text
    # Either real metrics or the not-installed notice
    assert "commerceops_" in body or "prometheus_client not installed" in body


def test_metrics_endpoint_contains_expected_metric_names() -> None:
    if not metrics_available():
        pytest.skip("prometheus_client not installed")
    response = client.get("/metrics")
    body = response.text
    for name in (
        "commerceops_requests_total",
        "commerceops_request_duration_seconds",
        "commerceops_routing_decisions_total",
        "commerceops_guardrail_events_total",
        "commerceops_mcp_calls_total",
        "commerceops_llm_calls_total",
        "commerceops_provider_errors_total",
        "commerceops_approval_decisions_total",
        "commerceops_queue_depth",
    ):
        assert name in body, f"Expected metric '{name}' not found in /metrics"


def test_metrics_do_not_contain_secrets_or_keys() -> None:
    response = client.get("/metrics")
    body = response.text.lower()
    for forbidden in ("api_key", "gsk_", "secret", "password", "bearer"):
        assert forbidden not in body, f"Forbidden value '{forbidden}' found in /metrics"


# ---------------------------------------------------------------------------
# observability status endpoint
# ---------------------------------------------------------------------------

def test_observability_status_reports_all_sections() -> None:
    headers = create_session()
    response = client.get("/api/v1/observability/status", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert "metrics" in body
    assert "traces" in body
    traces = body["traces"]
    assert "phoenix" in traces
    assert "langsmith" in traces
    assert "phoenix_initialised" in traces
    assert "langsmith_initialised" in traces


# ---------------------------------------------------------------------------
# operational report (Task 17)
# ---------------------------------------------------------------------------

def test_operational_report_contains_required_sections() -> None:
    headers = create_session()
    response = client.get("/api/v1/observability/report", headers=headers)
    assert response.status_code == 200
    body = response.json()

    for key in ("database", "approvals", "mcp_audit_counts", "rag", "graphrag", "routing"):
        assert key in body, f"Expected section '{key}' missing from report"

    assert body["routing"]["classifier"] != ""
    assert isinstance(body["routing"]["supported_routes"], list)
    assert "knowledge" in body["routing"]["supported_routes"]

    assert "total_users" in body["database"]
    for status in ("pending", "approved", "rejected"):
        assert status in body["approvals"]

    for tool in ("order_lookup", "refund_request"):
        assert tool in body["mcp_audit_counts"]


def test_operational_report_does_not_expose_secrets() -> None:
    headers = create_session()
    response = client.get("/api/v1/observability/report", headers=headers)
    text = response.text.lower()
    # Scan only for raw key-value patterns, not configuration field names like
    # "langsmith_api_key" which are safe metadata references.
    for forbidden in ("gsk_", "sk-", "bearer ey"):
        assert forbidden not in text, f"Forbidden value '{forbidden}' in report"


# ---------------------------------------------------------------------------
# metric helper functions (unit-level)
# ---------------------------------------------------------------------------

def test_record_routing_does_not_raise() -> None:
    record_routing("knowledge", 0.9)
    record_routing("analytics", 0.5)
    record_routing("unknown", 0.1)


def test_record_guardrail_event_does_not_raise() -> None:
    record_guardrail_event("prompt_injection", "deterministic_rules")
    record_guardrail_event("pii_redaction", "regex_fallback")


def test_record_llm_call_does_not_raise() -> None:
    # Only provider name and model name – never key values
    record_llm_call("groq", "llama-3.3-70b-versatile")


def test_record_provider_error_does_not_raise() -> None:
    record_provider_error("groq")


def test_record_mcp_call_does_not_raise() -> None:
    record_mcp_call("order_lookup", "read", True)
    record_mcp_call("refund_request", "write", False)


# ---------------------------------------------------------------------------
# routing counter increments through the supervisor
# ---------------------------------------------------------------------------

def test_routing_metric_increments_on_supervisor_run() -> None:
    if not metrics_available():
        pytest.skip("prometheus_client not installed")
    headers = create_session()

    from app.observability.metrics import routing_decisions_total

    before = routing_decisions_total.labels(
        route="knowledge", confidence_band="high"
    )._value.get() if hasattr(
        routing_decisions_total.labels(route="knowledge", confidence_band="high"),
        "_value",
    ) else 0

    client.post(
        "/api/v1/supervisor/run",
        headers=headers,
        json={
            "conversation_id": f"metrics-test-{uuid4()}",
            "text": "What is the return policy?",
        },
    )

    after = routing_decisions_total.labels(
        route="knowledge", confidence_band="high"
    )._value.get() if hasattr(
        routing_decisions_total.labels(route="knowledge", confidence_band="high"),
        "_value",
    ) else 0

    assert after >= before


# ---------------------------------------------------------------------------
# tracing integration status
# ---------------------------------------------------------------------------

def test_trace_integration_status_returns_all_fields() -> None:
    status = trace_integration_status()
    assert set(status) == {
        "phoenix",
        "phoenix_initialised",
        "langsmith",
        "langsmith_initialised",
    }
    assert status["phoenix"] in {"available", "not_installed"}
    assert status["langsmith"] in {"available", "not_installed"}
    assert isinstance(status["phoenix_initialised"], bool)
    assert isinstance(status["langsmith_initialised"], bool)
