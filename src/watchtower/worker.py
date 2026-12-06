"""Background worker entrypoint consuming Redis Streams & running LangGraph workflows."""

import asyncio
import signal

from watchtower.config import get_settings
from watchtower.infrastructure.redis.client import RedisClientManager
from watchtower.infrastructure.redis.consumer import AuditStreamWorker
from watchtower.infrastructure.redis.producer import OutboxDispatcher
from watchtower.infrastructure.redis.recovery import StreamRecoveryService
from watchtower.infrastructure.redis.streams import RedisStreamManager
from watchtower.persistence.database import DatabaseManager
from watchtower.policies.loader import load_policy_set
from watchtower.workflow.graph import WatchTowerAuditWorkflow


async def run_worker_loop() -> None:
    """Run outbox dispatcher, stream consumer, and recovery loop until stopped."""
    settings = get_settings()
    policy_set = load_policy_set(settings.policy_path)
    db = DatabaseManager(settings.database_url)
    redis_mgr = RedisClientManager(settings.redis_url)
    await redis_mgr.connect()
    streams = RedisStreamManager(redis_mgr)
    workflow = WatchTowerAuditWorkflow(
        db=db,
        policy_set=policy_set,
        dataset_version=settings.dataset_version,
    )

    async def _handle_call(call_id: str) -> str:
        res = await workflow.run_for_call(call_id)
        return str(res.get("final_status", "INDETERMINATE"))

    dispatcher = OutboxDispatcher(db=db, streams=streams)
    worker = AuditStreamWorker(db=db, streams=streams, handler=_handle_call)
    recovery = StreamRecoveryService(streams=streams, worker=worker)

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop_event.set)

    try:
        while not stop_event.is_set():
            await dispatcher.dispatch_pending(batch_size=50)
            await worker.process_once(count=10)
            await recovery.recover_abandoned(min_idle_ms=30_000, count=5)
            await asyncio.sleep(0.5)
    finally:
        await redis_mgr.close()
        await db.dispose()


if __name__ == "__main__":
    asyncio.run(run_worker_loop())
