"""
Short-term memory — Redis-backed key/value store for session-scoped context
(e.g. the current agent pipeline run, recent conversation turns). Long-term,
durable preferences live in Postgres (UserPreference) + ChromaDB instead.
"""

import json
from typing import Any

import redis.asyncio as redis

from app.core.config import settings

_DEFAULT_TTL_SECONDS = 60 * 60 * 6  # 6 hours


class ShortTermMemory:
    def __init__(self) -> None:
        self._redis = redis.from_url(settings.REDIS_URL, decode_responses=True)

    async def set(self, key: str, value: Any, ttl: int = _DEFAULT_TTL_SECONDS) -> None:
        await self._redis.set(key, json.dumps(value), ex=ttl)

    async def get(self, key: str) -> Any | None:
        raw = await self._redis.get(key)
        return json.loads(raw) if raw else None

    async def delete(self, key: str) -> None:
        await self._redis.delete(key)

    async def append_to_list(self, key: str, item: Any, max_len: int = 50, ttl: int = _DEFAULT_TTL_SECONDS) -> None:
        await self._redis.rpush(key, json.dumps(item))
        await self._redis.ltrim(key, -max_len, -1)
        await self._redis.expire(key, ttl)

    async def get_list(self, key: str) -> list[Any]:
        items = await self._redis.lrange(key, 0, -1)
        return [json.loads(i) for i in items]


short_term_memory = ShortTermMemory()
