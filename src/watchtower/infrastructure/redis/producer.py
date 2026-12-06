"""Transactional outbox dispatcher publishing PostgreSQL outbox rows to Redis Streams."""

from datetime import UTC, datetime

from sqlalchemy import select

from watchtower.domain.enums import ProcessingStatus
from watchtower.infrastructure.redis.streams import AUDIT_STREAM, RedisStreamManager
from watchtower.infrastructure.sse import SseEventBus
from watchtower.persistence.database import DatabaseManager
from watchtower.persistence.models import OutboxEventModel


class OutboxDispatcher:
    """Reliably dispatches ACCEPTED outbox rows to Redis Streams and marks QUEUED."""

    def __init__(
        self,
        db: DatabaseManager,
        streams: RedisStreamManager,
        sse_bus: SseEventBus | None = None,
    ) -> None:
        self.db = db
        self.streams = streams
        self.sse_bus = sse_bus

    async def dispatch_pending(self, batch_size: int = 50) -> int:
        """Publish unpublished ACCEPTED outbox records to Redis Streams.

        Crash-safe: if crash occurs after XADD and before DB commit, the row remains
        ACCEPTED and will be re-published; downstream consumers deduplicate via
        idempotency_key.
        """
        published = 0
        async with self.db.session() as session:
            stmt = (
                select(OutboxEventModel)
                .where(OutboxEventModel.processing_status == ProcessingStatus.ACCEPTED.value)
                .order_by(OutboxEventModel.created_at.asc())
                .limit(batch_size)
            )
            rows = (await session.execute(stmt)).scalars().all()
            for row in rows:
                try:
                    await self.streams.publish(
                        AUDIT_STREAM,
                        {
                            "outbox_id": row.outbox_id,
                            "call_id": row.call_id,
                            "event_type": row.event_type,
                            "idempotency_key": row.idempotency_key,
                        },
                    )
                    row.processing_status = ProcessingStatus.QUEUED.value
                    row.published_at = datetime.now(UTC)
                    published += 1
                    if self.sse_bus is not None:
                        self.sse_bus.publish(
                            "call_queued",
                            ProcessingStatus.QUEUED.value,
                            f"Call {row.call_id} queued on Redis Stream.",
                            call_id=row.call_id,
                        )
                except Exception as exc:
                    row.retry_count += 1
                    row.last_error = str(exc)[:500]
        return published
