from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(UTC)


class HealthResponse(BaseModel):
    status: str = "ok"
    app_name: str
    environment: str


class APIError(BaseModel):
    code: str
    message: str
    request_id: str
    details: dict[str, Any] | None = None


class RequestEnvelope(BaseModel):
    request_id: str = Field(default_factory=lambda: str(uuid4()))
    created_at: datetime = Field(default_factory=utc_now)
