from typing import Literal

from pydantic import BaseModel, Field


class JobRequest(BaseModel):
    job_type: Literal["chat", "health_check"]
    conversation_id: str | None = Field(default=None, max_length=128)


class JobResponse(BaseModel):
    job_id: str
    status: str
    backend: str


class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    attempt: int = 0
    created_at: float | None = None
    updated_at: float | None = None
    error: str | None = None
    result: dict | None = None
