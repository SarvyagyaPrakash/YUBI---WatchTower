"""Bounded-concurrency Redis Stream consumer with retry limits and DLQ."""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from sqlalchemy import select

from watchtower.domain.enums import ProcessingStatus
from watchtower.infrastructure.redis.streams import AUDIT_GROUP, AUDIT_STREAM, RedisStreamManager
from watchtower.infrastructure.sse import SseEventBus
from watchtower.persistence.database import DatabaseManager
from watchtower.persistence.models import OutboxEventModel


class AuditStreamWorker:
    """Consumes audit jobs from Redis Streams with at-least-once semantics."""

    def __init__(
        self,
        db: DatabaseManager,
        streams: RedisStreamManager,
        handler: Callable[[str], Awaitable[str]],
        consumer_name: str = "worker-1",
        max_retries: int = 3,
        concurrency: int = 4,
        sse_bus: SseEventBus | None = None,
    ) -> None:
        self.db = db
        self.streams = streams
        self.handler = handler
        self.consumer_name = consumer_name
        self.max_retries = max_retries
        self.semaphore = asyncio.Semaphore(concurrency)
        self.sse_bus = sse_bus

    async def process_once(self, count: int = 10) -> int:
        """Consume and process up to `count` messages from the stream."""
        messages = await self.streams.consume(
            consumer_name=self.consumer_name,
            stream=AUDIT_STREAM,
            group=AUDIT_GROUP,
            count=count,
        )
        if not messages:
            return 0
        await asyncio.gather(*(self._handle_message(msg_id, fields) for msg_id, fields in messages))
        return len(messages)

    async def _handle_message(self, msg_id: str, fields: dict[str, str]) -> None:
        async with self.semaphore:
            outbox_id = fields.get("outbox_id", "")
            call_id = fields.get("call_id", "")
            if not call_id:
                await self.streams.publish_dlq(msg_id, fields, "Missing call_id in stream message")
                await self.streams.ack(msg_id, AUDIT_STREAM, AUDIT_GROUP)
                return

            # Idempotency check: if already COMPLETED or NEEDS_REVIEW, ACK and skip
            async with self.db.session() as session:
                row = (
                    await session.execute(
                        select(OutboxEventModel).where(OutboxEventModel.outbox_id == outbox_id)
                    )
                ).scalar_one_or_none()
                if row is not None and row.processing_status in (
                    ProcessingStatus.COMPLETED.value,
                    ProcessingStatus.NEEDS_REVIEW.value,
                ):
                    await self.streams.ack(msg_id, AUDIT_STREAM, AUDIT_GROUP)
                    return
                if row is not None:
                    row.processing_status = ProcessingStatus.PROCESSING.value

            if self.sse_bus is not None:
                self.sse_bus.publish(
                    "processing_started",
                    ProcessingStatus.PROCESSING.value,
                    f"Processing audit workflow for {call_id}.",
                    call_id=call_id,
                )

            try:
                final_status = await self.handler(call_id)
                async with self.db.session() as session:
                    row = (
                        await session.execute(
                            select(OutboxEventModel).where(OutboxEventModel.outbox_id == outbox_id)
                        )
                    ).scalar_one_or_none()
                    if row is not None:
                        row.processing_status = (
                            ProcessingStatus.NEEDS_REVIEW.value
                            if final_status in ("DISAGREEMENT", "INDETERMINATE")
                            else ProcessingStatus.COMPLETED.value
                        )
                        row.completed_at = datetime.now(UTC)
                await self.streams.ack(msg_id, AUDIT_STREAM, AUDIT_GROUP)
            except Exception as exc:
                async with self.db.session() as session:
                    row = (
                        await session.execute(
                            select(OutboxEventModel).where(OutboxEventModel.outbox_id == outbox_id)
                        )
                    ).scalar_one_or_none()
                    retries = (row.retry_count + 1) if row is not None else self.max_retries
                    if row is not None:
                        row.retry_count = retries
                        row.last_error = str(exc)[:500]
                        if retries >= self.max_retries:
                            row.processing_status = ProcessingStatus.FAILED.value
                        else:
                            row.processing_status = ProcessingStatus.QUEUED.value

                if self.sse_bus is not None:
                    self.sse_bus.publish(
                        "processing_failed",
                        ProcessingStatus.FAILED.value,
                        f"Audit workflow failed for {call_id}: {exc}",
                        call_id=call_id,
                    )

                if retries >= self.max_retries:
                    await self.streams.publish_dlq(msg_id, fields, str(exc))
                    await self.streams.ack(msg_id, AUDIT_STREAM, AUDIT_GROUP)
