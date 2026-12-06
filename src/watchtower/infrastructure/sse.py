"""Server-Sent Events (SSE) broadcaster for real-time audit status updates."""

import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(frozen=True)
class SseEvent:
    """Real-time status notification (never contains sensitive transcript text)."""

    event_id: int
    event_type: str
    call_id: str | None
    run_id: str | None
    status: str
    detail: str
    timestamp: str

    def format_sse(self) -> str:
        data = json.dumps(
            {
                "event_id": self.event_id,
                "event_type": self.event_type,
                "call_id": self.call_id,
                "run_id": self.run_id,
                "status": self.status,
                "detail": self.detail,
                "timestamp": self.timestamp,
            }
        )
        return f"id: {self.event_id}\nevent: {self.event_type}\ndata: {data}\n\n"


class SseEventBus:
    """Fan-out pub/sub bus for SSE subscribers."""

    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[SseEvent]] = set()
        self._seq = 0

    def publish(
        self,
        event_type: str,
        status: str,
        detail: str,
        call_id: str | None = None,
        run_id: str | None = None,
    ) -> SseEvent:
        self._seq += 1
        ev = SseEvent(
            event_id=self._seq,
            event_type=event_type,
            call_id=call_id,
            run_id=run_id,
            status=status,
            detail=detail,
            timestamp=datetime.now(UTC).isoformat(),
        )
        for q in list(self._subscribers):
            if q.full():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            q.put_nowait(ev)
        return ev

    async def subscribe(self) -> AsyncIterator[str]:
        queue: asyncio.Queue[SseEvent] = asyncio.Queue(maxsize=200)
        self._subscribers.add(queue)
        try:
            while True:
                try:
                    ev = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield ev.format_sse()
                except TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            self._subscribers.discard(queue)
