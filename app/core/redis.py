from __future__ import annotations

from typing import Any

from redis.asyncio import Redis

from app.core.config import get_settings

_redis_client: Redis[Any] | None = None


async def get_redis_client() -> Redis[Any]:
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        _redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
    return _redis_client


async def close_redis_client() -> None:
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None
