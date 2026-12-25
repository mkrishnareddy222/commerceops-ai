from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ChatResponse:
    content: str
    model: str
    provider: str
