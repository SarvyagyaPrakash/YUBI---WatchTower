"""Policy metadata caching and rate-limiting helpers."""

import json

from watchtower.domain.policies import PolicySet
from watchtower.infrastructure.redis.client import RedisClientManager


class RedisPolicyCache:
    """Caches serialized policy metadata in Redis (or fallback store)."""

    def __init__(self, manager: RedisClientManager, ttl_seconds: int = 300) -> None:
        self.manager = manager
        self.ttl_seconds = ttl_seconds

    async def set_policy_set(self, policy_set: PolicySet) -> None:
        key = f"watchtower:policy:{policy_set.policy_set_id}:{policy_set.version}"
        payload = json.dumps(policy_set.model_dump(mode="json"))
        if self.manager.using_fallback or self.manager.client is None:
            await self.manager.fallback_store.set(key, payload, ex=self.ttl_seconds)
            return
        await self.manager.client.set(key, payload, ex=self.ttl_seconds)

    async def get_policy_set(self, policy_set_id: str, version: str) -> PolicySet | None:
        key = f"watchtower:policy:{policy_set_id}:{version}"
        if self.manager.using_fallback or self.manager.client is None:
            raw = await self.manager.fallback_store.get(key)
        else:
            raw = await self.manager.client.get(key)
        if not raw:
            return None
        return PolicySet.model_validate_json(raw)
