"""Prometheus metrics for CommerceOps AI.

The module is intentionally thin – it exposes a single registry and
pre-defined metric objects so every part of the application imports
from one place.  Metric names follow the commerceops_ prefix required
by Task 18.
"""

from importlib.util import find_spec


def _prometheus_available() -> bool:
    return find_spec("prometheus_client") is not None


if _prometheus_available():
    from prometheus_client import (
        REGISTRY,
        Counter,
        Gauge,
        Histogram,
    )

    # --- requests --------------------------------------------------------
    requests_total = Counter(
        "commerceops_requests_total",
        "Total HTTP requests processed",
        ["method", "endpoint", "status_code"],
    )
    request_duration_seconds = Histogram(
        "commerceops_request_duration_seconds",
        "HTTP request duration in seconds",
        ["method", "endpoint"],
        buckets=(0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0),
    )

    # --- queue / worker --------------------------------------------------
    queue_depth = Gauge(
        "commerceops_queue_depth",
        "Number of jobs currently sitting in the queue",
    )
    worker_jobs_total = Counter(
        "commerceops_worker_jobs_total",
        "Background jobs processed by the worker",
        ["status"],
    )

    # --- guardrails ------------------------------------------------------
    guardrail_events_total = Counter(
        "commerceops_guardrail_events_total",
        "Guardrail events fired (input blocks, PII redactions, output blocks)",
        ["event_type", "backend"],
    )

    # --- approvals -------------------------------------------------------
    approval_wait_seconds = Histogram(
        "commerceops_approval_wait_seconds",
        "Seconds a request spent waiting for human approval",
        buckets=(10.0, 30.0, 60.0, 300.0, 600.0, 1800.0, 3600.0),
    )
    approval_decisions_total = Counter(
        "commerceops_approval_decisions_total",
        "Approval decisions recorded",
        ["decision"],
    )

    # --- MCP tools -------------------------------------------------------
    mcp_calls_total = Counter(
        "commerceops_mcp_calls_total",
        "MCP tool calls dispatched",
        ["tool_name", "action", "allowed"],
    )

    # --- retrieval -------------------------------------------------------
    retrieval_duration_seconds = Histogram(
        "commerceops_retrieval_duration_seconds",
        "RAG / GraphRAG retrieval duration in seconds",
        ["retriever"],
        buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
    )

    # --- LLM / provider --------------------------------------------------
    llm_calls_total = Counter(
        "commerceops_llm_calls_total",
        "LLM provider calls dispatched",
        ["provider", "model"],
    )
    provider_errors_total = Counter(
        "commerceops_provider_errors_total",
        "LLM provider errors",
        ["provider"],
    )
    credential_validation_total = Counter(
        "commerceops_credential_validation_total",
        "Credential validation attempts",
        ["provider", "result"],
    )

    # --- routing ---------------------------------------------------------
    routing_decisions_total = Counter(
        "commerceops_routing_decisions_total",
        "Routing decisions by intent",
        ["route", "confidence_band"],
    )

    _METRICS_AVAILABLE = True

else:
    # Stub objects so imports never fail when prometheus_client is absent.
    class _Noop:  # type: ignore[no-redef]
        def __getattr__(self, _name: str):
            return self

        def __call__(self, *_args, **_kwargs):
            return self

        def labels(self, **_kwargs):
            return self

        def inc(self, *_args, **_kwargs) -> None:
            pass

        def dec(self, *_args, **_kwargs) -> None:
            pass

        def set(self, *_args, **_kwargs) -> None:
            pass

        def observe(self, *_args, **_kwargs) -> None:
            pass

    requests_total = _Noop()  # type: ignore[assignment]
    request_duration_seconds = _Noop()  # type: ignore[assignment]
    queue_depth = _Noop()  # type: ignore[assignment]
    worker_jobs_total = _Noop()  # type: ignore[assignment]
    guardrail_events_total = _Noop()  # type: ignore[assignment]
    approval_wait_seconds = _Noop()  # type: ignore[assignment]
    approval_decisions_total = _Noop()  # type: ignore[assignment]
    mcp_calls_total = _Noop()  # type: ignore[assignment]
    retrieval_duration_seconds = _Noop()  # type: ignore[assignment]
    llm_calls_total = _Noop()  # type: ignore[assignment]
    provider_errors_total = _Noop()  # type: ignore[assignment]
    credential_validation_total = _Noop()  # type: ignore[assignment]
    routing_decisions_total = _Noop()  # type: ignore[assignment]
    REGISTRY = None  # type: ignore[assignment]
    _METRICS_AVAILABLE = False


def metrics_available() -> bool:
    return _METRICS_AVAILABLE


def record_routing(route: str, confidence: float) -> None:
    band = (
        "high" if confidence >= 0.7
        else "medium" if confidence >= 0.4
        else "low"
    )
    routing_decisions_total.labels(route=route, confidence_band=band).inc()


def record_guardrail_event(event_type: str, backend: str) -> None:
    guardrail_events_total.labels(event_type=event_type, backend=backend).inc()


def record_llm_call(provider: str, model: str) -> None:
    llm_calls_total.labels(provider=provider, model=model).inc()


def record_provider_error(provider: str) -> None:
    provider_errors_total.labels(provider=provider).inc()


def record_mcp_call(tool_name: str, action: str, allowed: bool) -> None:
    mcp_calls_total.labels(
        tool_name=tool_name,
        action=action,
        allowed=str(allowed).lower(),
    ).inc()
