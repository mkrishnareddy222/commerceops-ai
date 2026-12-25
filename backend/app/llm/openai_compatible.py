import httpx

from app.llm.types import ChatResponse


class OpenAICompatibleClient:
    def __init__(
        self,
        api_key: str,
        model: str,
        endpoint: str,
        provider: str,
        timeout_seconds: float = 60,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.endpoint = endpoint
        self.provider = provider
        self.timeout_seconds = timeout_seconds
        self.extra_headers = extra_headers or {}

    async def generate(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int | None = None,
    ) -> ChatResponse:
        payload: dict[str, object] = {
            "model": model or self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            **self.extra_headers,
        }

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            try:
                response = await client.post(
                    self.endpoint,
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                detail = exc.response.text[:500]
                raise RuntimeError(
                    f"{self.provider} request failed: {detail}"
                ) from exc
            except httpx.TimeoutException as exc:
                raise RuntimeError(f"{self.provider} request timed out") from exc

        body = response.json()
        return ChatResponse(
            content=body["choices"][0]["message"]["content"],
            model=body.get("model", model or self.model),
            provider=self.provider,
        )

    async def generate_structured(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        temperature: float = 0.1,
    ) -> dict:
        import json

        response = await self.generate(
            messages,
            model=model,
            temperature=temperature,
        )
        try:
            parsed = json.loads(response.content)
        except json.JSONDecodeError as exc:
            raise RuntimeError("Provider returned invalid JSON") from exc
        if not isinstance(parsed, dict):
            raise RuntimeError("Provider returned invalid structured output")
        return parsed
