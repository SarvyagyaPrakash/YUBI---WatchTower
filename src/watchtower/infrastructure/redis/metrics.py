"""Queue backlog and Redis Stream metrics."""

from typing import Any

from watchtower.infrastructure.redis.streams import (
    AUDIT_DLQ_STREAM,
    AUDIT_GROUP,
    AUDIT_STREAM,
    RedisStreamManager,
)


async def collect_queue_metrics(streams: RedisStreamManager) -> dict[str, Any]:
    """Return queue backlog, pending count, and dead-letter count."""
    stream_len = await streams.stream_length(AUDIT_STREAM)
    pending = await streams.pending_count(AUDIT_STREAM, AUDIT_GROUP)
    dlq_len = await streams.stream_length(AUDIT_DLQ_STREAM)
    health = await streams.manager.health()
    return {
        "redis_mode": health["mode"],
        "connected": health["connected"],
        "stream_name": AUDIT_STREAM,
        "consumer_group": AUDIT_GROUP,
        "stream_length": stream_len,
        "pending_messages": pending,
        "dead_letter_count": dlq_len,
    }
