from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ProviderDefinition:
    id: str
    name: str
    endpoint: str
    models: tuple[str, ...]
    extra_headers: tuple[tuple[str, str], ...] = ()


PROVIDER_REGISTRY: dict[str, ProviderDefinition] = {
    "groq": ProviderDefinition(
        id="groq",
        name="Groq",
        endpoint="https://api.groq.com/openai/v1/chat/completions",
        models=(
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "openai/gpt-oss-120b",
            "qwen/qwen3-32b",
        ),
    ),
    "openrouter": ProviderDefinition(
        id="openrouter",
        name="OpenRouter",
        endpoint="https://openrouter.ai/api/v1/chat/completions",
        models=(
            "openai/gpt-4o-mini",
            "anthropic/claude-3.5-sonnet",
            "google/gemini-2.0-flash-001",
            "meta-llama/llama-3.3-70b-instruct",
        ),
        extra_headers=(
            ("HTTP-Referer", "http://localhost:5173"),
            ("X-Title", "CommerceOps AI"),
        ),
    ),
    "openai": ProviderDefinition(
        id="openai",
        name="OpenAI",
        endpoint="https://api.openai.com/v1/chat/completions",
        models=("gpt-4o-mini", "gpt-4o", "gpt-4.1-mini", "gpt-4.1"),
    ),
}


def get_provider(provider_id: str) -> ProviderDefinition:
    try:
        return PROVIDER_REGISTRY[provider_id]
    except KeyError as exc:
        raise RuntimeError(f"Unsupported provider: {provider_id}") from exc
