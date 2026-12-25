import json
import time
from typing import Protocol

from redis.asyncio import Redis


class ChatCache(Protocol):
    async def get(self, conversation_id: str) -> list[dict[str, str]]:
        ...

    async def set(self, conversation_id: str, messages: list[dict[str, str]]) -> None:
        ...


class MemoryChatCache:
    def __init__(self, ttl_seconds: int = 86_400) -> None:
        self._messages: dict[str, tuple[float, list[dict[str, str]]]] = {}
        self._ttl_seconds = ttl_seconds

    async def get(self, conversation_id: str) -> list[dict[str, str]]:
        entry = self._messages.get(conversation_id)
        if entry is None:
            return []

        expires_at, messages = entry
        if expires_at <= time.time():
            self._messages.pop(conversation_id, None)
            return []
        return [message.copy() for message in messages]

    async def set(self, conversation_id: str, messages: list[dict[str, str]]) -> None:
        self._messages[conversation_id] = (
            time.time() + self._ttl_seconds,
            [message.copy() for message in messages],
        )


class RedisChatCache:
    def __init__(self, redis_url: str, ttl_seconds: int = 86_400) -> None:
        self._redis = Redis.from_url(redis_url, decode_responses=True)
        self._ttl_seconds = ttl_seconds

    async def get(self, conversation_id: str) -> list[dict[str, str]]:
        value = await self._redis.get(self._key(conversation_id))
        if value is None:
            return []
        parsed = json.loads(value)
        if not isinstance(parsed, list):
            return []
        return parsed

    async def set(self, conversation_id: str, messages: list[dict[str, str]]) -> None:
        await self._redis.set(
            self._key(conversation_id),
            json.dumps(messages),
            ex=self._ttl_seconds,
        )

    @staticmethod
    def _key(conversation_id: str) -> str:
        return f"commerceops:chat:{conversation_id}"


class HybridChatCache:
    def __init__(self, redis_url: str, ttl_seconds: int = 86_400) -> None:
        self._redis = RedisChatCache(redis_url, ttl_seconds)
        self._memory = MemoryChatCache(ttl_seconds)

    async def get(self, conversation_id: str) -> list[dict[str, str]]:
        try:
            return await self._redis.get(conversation_id)
        except Exception:
            return await self._memory.get(conversation_id)

    async def set(self, conversation_id: str, messages: list[dict[str, str]]) -> None:
        try:
            await self._redis.set(conversation_id, messages)
        except Exception:
            await self._memory.set(conversation_id, messages)
