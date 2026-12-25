from typing import Literal

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1)


class ChatRequest(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=128)
    message: str = Field(min_length=1, max_length=20_000)


class ChatResponse(BaseModel):
    conversation_id: str
    role: Literal["assistant"] = "assistant"
    content: str
    compacted: bool = False
    intent: str = "unknown"
    route: str = "unknown"
    confidence: float = 0.0
    grounded: bool = False
    refused: bool = False
    refusal_reason: str | None = None
    sources: list[dict] = Field(default_factory=list)
    approval_id: str | None = None


class ChatHistoryResponse(BaseModel):
    conversation_id: str
    messages: list[ChatMessage]
