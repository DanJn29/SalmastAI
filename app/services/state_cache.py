from __future__ import annotations

from typing import Any

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.domain.enums import ConversationStage


class StateCache:
    def __init__(self, redis_client: Redis[Any]) -> None:
        self.redis_client = redis_client

    async def claim_update(self, update_id: int, ttl_seconds: int = 3600) -> bool:
        try:
            claimed = await self.redis_client.set(
                f"telegram:update:{update_id}",
                "1",
                ex=ttl_seconds,
                nx=True,
            )
            return bool(claimed)
        except RedisError:
            return True

    async def release_update(self, update_id: int) -> None:
        try:
            await self.redis_client.delete(f"telegram:update:{update_id}")
        except RedisError:
            return None

    async def set_conversation_stage(
        self,
        conversation_id: int,
        stage: ConversationStage,
        ttl_seconds: int = 1800,
    ) -> None:
        try:
            await self.redis_client.set(
                f"conversation:{conversation_id}:stage",
                stage.value,
                ex=ttl_seconds,
            )
        except RedisError:
            return None

    async def get_conversation_stage(self, conversation_id: int) -> ConversationStage | None:
        try:
            value = await self.redis_client.get(f"conversation:{conversation_id}:stage")
        except RedisError:
            return None

        if not value:
            return None
        try:
            return ConversationStage(value)
        except ValueError:
            return None
