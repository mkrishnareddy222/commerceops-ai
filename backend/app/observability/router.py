"""Observability API endpoints.

Exposes:
  GET /metrics                   – Prometheus text exposition (Task 18)
  GET /api/v1/observability/status – integration status for both traces
  GET /api/v1/observability/report – operational report (Task 17)
"""

from fastapi import APIRouter, Response

from app.observability.metrics import REGISTRY, metrics_available
from app.observability.report import build_report
from app.observability.tracing import integration_status as trace_status

router = APIRouter(tags=["observability"])


@router.get("/metrics", include_in_schema=False)
def prometheus_metrics() -> Response:
    if not metrics_available() or REGISTRY is None:
        return Response(
            content="# prometheus_client not installed\n",
            media_type="text/plain; version=0.0.4",
        )

    from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

    return Response(
        content=generate_latest(REGISTRY),
        media_type=CONTENT_TYPE_LATEST,
    )


@router.get("/api/v1/observability/status")
def observability_status() -> dict:
    return {
        "metrics": "enabled" if metrics_available() else "prometheus_client_not_installed",
        "traces": trace_status(),
    }


@router.get("/api/v1/observability/report")
def operational_report() -> dict:
    return build_report()
