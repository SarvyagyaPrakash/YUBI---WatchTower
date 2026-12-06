"""Managed async Redis connection pool with local in-memory Streams fallback."""

import asyncio
from dataclasses import dataclass, field
from time import monotonic
from typing import Any

import redis.asyncio as aioredis


@dataclass
class InMemoryMessage:
    msg_id: str
    fields: dict[str, str]
    delivered_at: float = 0.0
    consumer: str | None = None
    delivery_count: int = 0


class InMemoryStreamStore:
    """In-process async Redis-Streams-compatible store for local/test runs without Redis."""

    def __init__(self) -> None:
        self._streams: dict[str, list[InMemoryMessage]] = {}
        self._groups: dict[tuple[str, str], int] = {}
        self._pending: dict[tuple[str, str], dict[str, InMemoryMessage]] = {}
        self._kv: dict[str, str] = {}
        self._seq: int = 0
        self._lock = asyncio.Lock()

    async def ping(self) -> bool:
        return True

    async def xadd(
        self, stream: str, fields: dict[str, str], maxlen: int | None = None
    ) -> str:
        async with self._lock:
            self._seq += 1
            msg_id = f"{int(monotonic() * 1000)}-{self._seq}"
            entries = self._streams.setdefault(stream, [])
            entries.append(InMemoryMessage(msg_id=msg_id, fields=dict(fields)))
            if maxlen is not None and len(entries) > maxlen:
                del entries[: len(entries) - maxlen]
            return msg_id

    async def xgroup_create(self, stream: str, group: str) -> None:
        async with self._lock:
            self._streams.setdefault(stream, [])
            self._groups.setdefault((stream, group), 0)
            self._pending.setdefault((stream, group), {})

    async def xreadgroup(
        self,
        group: str,
        consumer: str,
        stream: str,
        count: int = 10,
    ) -> list[tuple[str, dict[str, str]]]:
        async with self._lock:
            entries = self._streams.get(stream, [])
            cursor = self._groups.get((stream, group), 0)
            batch = entries[cursor : cursor + count]
            self._groups[(stream, group)] = cursor + len(batch)
            pending_map = self._pending.setdefault((stream, group), {})
            now = monotonic()
            out: list[tuple[str, dict[str, str]]] = []
            for msg in batch:
                msg.delivered_at = now
                msg.consumer = consumer
                msg.delivery_count += 1
                pending_map[msg.msg_id] = msg
                out.append((msg.msg_id, dict(msg.fields)))
            return out

    async def xack(self, stream: str, group: str, msg_id: str) -> int:
        async with self._lock:
            pending_map = self._pending.get((stream, group), {})
            return 1 if pending_map.pop(msg_id, None) is not None else 0

    async def xpending(self, stream: str, group: str) -> int:
        async with self._lock:
            return len(self._pending.get((stream, group), {}))

    async def xautoclaim(
        self,
        stream: str,
        group: str,
        consumer: str,
        min_idle_ms: int,
        count: int = 10,
    ) -> list[tuple[str, dict[str, str]]]:
        async with self._lock:
            pending_map = self._pending.get((stream, group), {})
            now = monotonic()
            claimed: list[tuple[str, dict[str, str]]] = []
            for msg in list(pending_map.values()):
                if (now - msg.delivered_at) * 1000.0 >= min_idle_ms:
                    msg.delivered_at = now
                    msg.consumer = consumer
                    msg.delivery_count += 1
                    claimed.append((msg.msg_id, dict(msg.fields)))
                    if len(claimed) >= count:
                        break
            return claimed

    async def xlen(self, stream: str) -> int:
        async with self._lock:
            return len(self._streams.get(stream, []))

    async def get(self, key: str) -> str | None:
        return self._kv.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self._kv[key] = value


@dataclass
class RedisClientManager:
    """Manages a shared redis-py async ConnectionPool with safe local fallback."""

    redis_url: str
    pool: aioredis.ConnectionPool | None = field(default=None, init=False)
    client: aioredis.Redis | None = field(default=None, init=False)
    fallback_store: InMemoryStreamStore = field(default_factory=InMemoryStreamStore, init=False)
    using_fallback: bool = field(default=False, init=False)

    async def connect(self) -> None:
        """Initialize connection pool or switch to fallback if Redis is unavailable."""
        if self.redis_url.startswith("memory://"):
            self.using_fallback = True
            return
        try:
            self.pool = aioredis.ConnectionPool.from_url(
                self.redis_url,
                decode_responses=True,
                max_connections=20,
            )
            self.client = aioredis.Redis(connection_pool=self.pool)
            await self.client.ping()
            self.using_fallback = False
        except Exception:
            self.using_fallback = True
            if self.client is not None:
                await self.client.aclose()
                self.client = None
            if self.pool is not None:
                await self.pool.disconnect()
                self.pool = None

    async def close(self) -> None:
        """Close pool and client cleanly."""
        if self.client is not None:
            await self.client.aclose()
            self.client = None
        if self.pool is not None:
            await self.pool.disconnect()
            self.pool = None

    async def health(self) -> dict[str, Any]:
        """Return Redis health status without fabricating connectivity."""
        if self.using_fallback or self.client is None:
            return {
                "status": "degraded_fallback",
                "connected": False,
                "mode": "in_memory_fallback",
                "detail": "Redis server unreachable; using in-process Streams fallback.",
            }
        try:
            ok = await self.client.ping()
            return {
                "status": "ok" if ok else "error",
                "connected": bool(ok),
                "mode": "redis",
                "detail": "Connected to Redis via async connection pool.",
            }
        except Exception as exc:
            return {
                "status": "error",
                "connected": False,
                "mode": "redis",
                "detail": f"Redis ping failed: {exc}",
            }
