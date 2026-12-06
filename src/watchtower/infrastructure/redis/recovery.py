"""Pending message inspection and abandoned message recovery (XPENDING / XAUTOCLAIM)."""

from watchtower.infrastructure.redis.consumer import AuditStreamWorker
from watchtower.infrastructure.redis.streams import AUDIT_GROUP, AUDIT_STREAM, RedisStreamManager


class StreamRecoveryService:
    """Recovers abandoned pending messages from crashed workers."""

    def __init__(self, streams: RedisStreamManager, worker: AuditStreamWorker) -> None:
        self.streams = streams
        self.worker = worker

    async def recover_abandoned(self, min_idle_ms: int = 30_000, count: int = 10) -> int:
        """Reclaim idle messages via XAUTOCLAIM and process them."""
        claimed = await self.streams.claim_abandoned(
            consumer_name=self.worker.consumer_name,
            min_idle_ms=min_idle_ms,
            stream=AUDIT_STREAM,
            group=AUDIT_GROUP,
            count=count,
        )
        for msg_id, fields in claimed:
            await self.worker._handle_message(msg_id, fields)
        return len(claimed)
