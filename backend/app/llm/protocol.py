from typing import Protocol


class ChatMessage(dict[str, str]):
    pass


class LLMResponse(Protocol):
    content: str
    model: str
    provider: str


class LLMClient(Protocol):
    async def generate(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int | None = None,
    ) -> LLMResponse:
        ...

    async def generate_structured(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        temperature: float = 0.1,
    ) -> dict:
        ...
