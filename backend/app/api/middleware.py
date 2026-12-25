from time import perf_counter
from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.observability.metrics import request_duration_seconds, requests_total


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get("x-request-id") or str(uuid4())
        request.state.request_id = request_id
        started = perf_counter()

        response = await call_next(request)

        elapsed = perf_counter() - started
        path = request.url.path
        method = request.method
        status = str(response.status_code)

        requests_total.labels(method=method, endpoint=path, status_code=status).inc()
        request_duration_seconds.labels(method=method, endpoint=path).observe(elapsed)

        response.headers["x-request-id"] = request_id
        response.headers["x-response-time-ms"] = str(round(elapsed * 1000, 2))
        return response
