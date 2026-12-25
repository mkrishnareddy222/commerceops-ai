"""Lightweight trace helpers for Phoenix (Arize) and LangSmith.

Both integrations are optional:
- Phoenix: auto-instruments with opentelemetry when ``arize-phoenix`` is
  installed and ``PHOENIX_COLLECTOR_ENDPOINT`` is reachable.
- LangSmith: activated by ``LANGSMITH_TRACING=true`` and a valid
  ``LANGSMITH_API_KEY``; uses the langsmith SDK when available.

Spans are always safe to call even when neither library is installed – the
helpers degrade silently.  API keys and credential values must NEVER be
passed to these helpers.
"""

from __future__ import annotations

import logging
from collections.abc import Generator
from contextlib import contextmanager
from importlib.util import find_spec
from typing import Any

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Availability helpers
# ---------------------------------------------------------------------------

def phoenix_available() -> bool:
    return (
        find_spec("opentelemetry") is not None
        and find_spec("opentelemetry.sdk") is not None
    )


def langsmith_available() -> bool:
    return find_spec("langsmith") is not None


# ---------------------------------------------------------------------------
# Phoenix / OpenTelemetry initialisation
# ---------------------------------------------------------------------------

_phoenix_initialised = False


def init_phoenix(endpoint: str | None = None) -> bool:
    """Attempt one-shot Phoenix OTLP initialisation.  Returns True on success."""
    global _phoenix_initialised
    if _phoenix_initialised:
        return True
    if not phoenix_available():
        return False

    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
            OTLPSpanExporter,
        )
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        resource = Resource.create({"service.name": "commerceops-ai"})
        exporter = OTLPSpanExporter(
            endpoint=f"{endpoint or 'http://localhost:6006'}/v1/traces"
        )
        provider = TracerProvider(resource=resource)
        provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)
        _phoenix_initialised = True
        return True
    except Exception as exc:  # noqa: BLE001
        logger.debug("Phoenix init skipped: %s", exc)
        return False


# ---------------------------------------------------------------------------
# LangSmith initialisation
# ---------------------------------------------------------------------------

_langsmith_initialised = False


def init_langsmith(api_key: str, project: str) -> bool:
    """Configure LangSmith client.  Returns True on success.

    The API key is used only server-side and is never placed in spans or logs.
    """
    global _langsmith_initialised
    if _langsmith_initialised:
        return True
    if not langsmith_available() or not api_key:
        return False

    try:
        import os

        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGCHAIN_API_KEY"] = api_key
        os.environ["LANGCHAIN_PROJECT"] = project
        _langsmith_initialised = True
        return True
    except Exception as exc:  # noqa: BLE001
        logger.debug("LangSmith init skipped: %s", exc)
        return False


# ---------------------------------------------------------------------------
# Span helpers
# ---------------------------------------------------------------------------

@contextmanager
def span(
    name: str,
    attributes: dict[str, Any] | None = None,
) -> Generator[Any, None, None]:
    """Context manager that creates an OTLP span when Phoenix is available.

    Usage::

        with span("rag_retrieval", {"query_length": len(query)}) as s:
            results = retrieve(query)
    """
    if not _phoenix_initialised:
        yield None
        return

    try:
        from opentelemetry import trace as otel_trace

        tracer = otel_trace.get_tracer("commerceops-ai")
        with tracer.start_as_current_span(name) as otel_span:
            if attributes:
                for key, value in attributes.items():
                    otel_span.set_attribute(key, str(value))
            yield otel_span
    except Exception as exc:  # noqa: BLE001
        logger.debug("Span creation failed: %s", exc)
        yield None


def record_llm_span(
    *,
    provider: str,
    model: str,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
    latency_seconds: float | None = None,
    error: str | None = None,
) -> None:
    """Record a named span for an LLM call.

    Provider/model names are recorded; API keys are intentionally excluded.
    """
    attrs: dict[str, Any] = {
        "llm.provider": provider,
        "llm.model": model,
    }
    if prompt_tokens is not None:
        attrs["llm.prompt_tokens"] = prompt_tokens
    if completion_tokens is not None:
        attrs["llm.completion_tokens"] = completion_tokens
    if latency_seconds is not None:
        attrs["llm.latency_seconds"] = round(latency_seconds, 4)
    if error is not None:
        attrs["llm.error"] = error

    with span("llm_call", attrs):
        pass


def record_retrieval_span(
    *,
    retriever: str,
    query_length: int,
    result_count: int,
    latency_seconds: float | None = None,
) -> None:
    attrs: dict[str, Any] = {
        "retrieval.retriever": retriever,
        "retrieval.query_length": query_length,
        "retrieval.result_count": result_count,
    }
    if latency_seconds is not None:
        attrs["retrieval.latency_seconds"] = round(latency_seconds, 4)

    with span("retrieval", attrs):
        pass


def integration_status() -> dict:
    return {
        "phoenix": "available" if phoenix_available() else "not_installed",
        "phoenix_initialised": _phoenix_initialised,
        "langsmith": "available" if langsmith_available() else "not_installed",
        "langsmith_initialised": _langsmith_initialised,
    }
