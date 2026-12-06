"""Redis Streams abstraction (XADD, XGROUP CREATE, XREADGROUP, XACK, XPENDING, XAUTOCLAIM)."""

from typing import Any

from redis.exceptions import ResponseError

from watchtower.infrastructure.redis.client import RedisClientManager

AUDIT_STREAM = "watchtower:audit:events"
AUDIT_DLQ_STREAM = "watchtower:audit:dlq"
AUDIT_GROUP = "watchtower-audit-workers"
DEFAULT_MAXLEN = 50_000


class RedisStreamManager:
    """Provides at-least-once Redis Streams operations over real Redis or local fallback."""

    def __init__(self, manager: RedisClientManager) -> None:
        self.manager = manager

    async def ensure_group(self, stream: str = AUDIT_STREAM, group: str = AUDIT_GROUP) -> None:
        """Create stream and consumer group idempotently (XGROUP CREATE ... MKSTREAM)."""
        if self.manager.using_fallback or self.manager.client is None:
            await self.manager.fallback_store.xgroup_create(stream, group)
            return
        try:
            await self.manager.client.xgroup_create(
                name=stream, groupname=group, id="0", mkstream=True
            )
        except ResponseError as exc:
            if "BUSYGROUP" not in str(exc):
                raise

    async def publish(
        self,
        stream: str,
        fields: dict[str, str],
        maxlen: int = DEFAULT_MAXLEN,
    ) -> str:
        """Publish a message to a Redis Stream (XADD with approximate MAXLEN retention)."""
        if self.manager.using_fallback or self.manager.client is None:
            return await self.manager.fallback_store.xadd(stream, fields, maxlen=maxlen)
        msg_id: str = await self.manager.client.xadd(
            name=stream,
            fields=dict(fields),  # type: ignore[arg-type]
            maxlen=maxlen,
            approximate=True,
        )
        return msg_id

    async def consume(
        self,
        consumer_name: str,
        stream: str = AUDIT_STREAM,
        group: str = AUDIT_GROUP,
        count: int = 10,
        block_ms: int = 100,
    ) -> list[tuple[str, dict[str, str]]]:
        """Read unacknowledged new messages for a consumer group (XREADGROUP)."""
        await self.ensure_group(stream, group)
        if self.manager.using_fallback or self.manager.client is None:
            return await self.manager.fallback_store.xreadgroup(
                group=group, consumer=consumer_name, stream=stream, count=count
            )
        raw: list[Any] = await self.manager.client.xreadgroup(
            groupname=group,
            consumername=consumer_name,
            streams={stream: ">"},
            count=count,
            block=block_ms,
        )
        messages: list[tuple[str, dict[str, str]]] = []
        for _stream_name, entries in raw:
            for msg_id, fields in entries:
                messages.append((msg_id, fields))
        return messages

    async def ack(
        self,
        msg_id: str,
        stream: str = AUDIT_STREAM,
        group: str = AUDIT_GROUP,
    ) -> int:
        """Acknowledge a processed message (XACK)."""
        if self.manager.using_fallback or self.manager.client is None:
            return await self.manager.fallback_store.xack(stream, group, msg_id)
        res: int = await self.manager.client.xack(stream, group, msg_id)
        return res

    async def pending_count(
        self,
        stream: str = AUDIT_STREAM,
        group: str = AUDIT_GROUP,
    ) -> int:
        """Inspect pending unacknowledged message count (XPENDING)."""
        if self.manager.using_fallback or self.manager.client is None:
            return await self.manager.fallback_store.xpending(stream, group)
        try:
            info = await self.manager.client.xpending(stream, group)
            return int(info.get("pending", 0)) if isinstance(info, dict) else 0
        except ResponseError:
            return 0

    async def claim_abandoned(
        self,
        consumer_name: str,
        min_idle_ms: int = 30_000,
        stream: str = AUDIT_STREAM,
        group: str = AUDIT_GROUP,
        count: int = 10,
    ) -> list[tuple[str, dict[str, str]]]:
        """Reclaim idle pending messages from crashed consumers (XAUTOCLAIM)."""
        await self.ensure_group(stream, group)
        if self.manager.using_fallback or self.manager.client is None:
            return await self.manager.fallback_store.xautoclaim(
                stream=stream,
                group=group,
                consumer=consumer_name,
                min_idle_ms=min_idle_ms,
                count=count,
            )
        res = await self.manager.client.xautoclaim(
            name=stream,
            groupname=group,
            consumername=consumer_name,
            min_idle_time=min_idle_ms,
            start_id="0-0",
            count=count,
        )
        entries = res[1] if len(res) > 1 else []
        return [(msg_id, fields) for msg_id, fields in entries]

    async def stream_length(self, stream: str) -> int:
        """Return current stream length (XLEN)."""
        if self.manager.using_fallback or self.manager.client is None:
            return await self.manager.fallback_store.xlen(stream)
        res: int = await self.manager.client.xlen(stream)
        return res

    async def publish_dlq(self, original_msg_id: str, fields: dict[str, str], error: str) -> str:
        """Send permanently failed message to the dead-letter stream."""
        dlq_fields = {
            **fields,
            "original_msg_id": original_msg_id,
            "dlq_error": error[:500],
        }
        return await self.publish(AUDIT_DLQ_STREAM, dlq_fields)
