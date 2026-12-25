import json

import httpx

from app.core.config import get_settings
from app.llm.types import ChatResponse


class GroqClient:
    provider = "groq"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
        max_retries: int | None = None,
    ) -> None:
        settings = get_settings()
        self.api_key = api_key if api_key is not None else settings.groq_api_key
        self.model = model or settings.groq_model
        self.timeout_seconds = timeout_seconds or settings.groq_timeout_seconds
        self.max_retries = (
            max_retries
            if max_retries is not None
            else settings.groq_max_retries
        )
        self.endpoint = "https://api.groq.com/openai/v1/chat/completions"

    async def generate(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int | None = None,
    ) -> ChatResponse:
        if not self.api_key:
            raise RuntimeError("Groq API key is not configured")

        payload: dict[str, object] = {
            "model": model or self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                    response = await client.post(
                        self.endpoint,
                        headers={
                            "Authorization": f"Bearer {self.api_key}",
                            "Content-Type": "application/json",
                        },
                        json=payload,
                    )
                    response.raise_for_status()
                body = response.json()
                return ChatResponse(
                    content=body["choices"][0]["message"]["content"],
                    model=body.get("model", model or self.model),
                    provider=self.provider,
                )
            except (httpx.TimeoutException, httpx.HTTPStatusError) as error:
                last_error = error
                if attempt >= self.max_retries:
                    break

        raise RuntimeError("Groq request failed") from last_error

    async def generate_structured(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        temperature: float = 0.1,
    ) -> dict:
        response = await self.generate(
            messages,
            model=model,
            temperature=temperature,
            max_tokens=None,
        )
        try:
            parsed = json.loads(response.content)
        except json.JSONDecodeError as error:
            raise RuntimeError("Provider returned invalid JSON") from error
        if not isinstance(parsed, dict):
            raise RuntimeError("Provider returned an invalid structured response")
        return parsed
