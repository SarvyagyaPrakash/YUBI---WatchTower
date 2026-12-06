"""Phase C integration tests: Redis Streams, Outbox, Recovery, LangGraph, Human Review, and API."""

from pathlib import Path

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from tests.conftest import make_event

from watchtower.config import Settings
from watchtower.domain.calls import CallCreate
from watchtower.domain.enums import Actor, EventType, ProcessingStatus
from watchtower.domain.policies import PolicySet
from watchtower.infrastructure.redis.client import RedisClientManager
from watchtower.infrastructure.redis.consumer import AuditStreamWorker
from watchtower.infrastructure.redis.metrics import collect_queue_metrics
from watchtower.infrastructure.redis.producer import OutboxDispatcher
from watchtower.infrastructure.redis.recovery import StreamRecoveryService
from watchtower.infrastructure.redis.streams import (
    AUDIT_DLQ_STREAM,
    AUDIT_GROUP,
    AUDIT_STREAM,
    RedisStreamManager,
)
from watchtower.main import create_app
from watchtower.persistence.database import DatabaseManager
from watchtower.persistence.models import DisagreementModel, OutboxEventModel
from watchtower.persistence.repository import WatchTowerRepository
from watchtower.workflow.graph import WatchTowerAuditWorkflow


async def test_transactional_outbox_redis_stream_dlq_and_recovery(
    tmp_path: Path,
    default_policy_set: PolicySet,
) -> None:
    db = DatabaseManager(f"sqlite+aiosqlite:///{tmp_path / 'phase_c_outbox.db'}")
    await db.create_tables()
    redis_mgr = RedisClientManager("memory://")
    await redis_mgr.connect()
    streams = RedisStreamManager(redis_mgr)
    workflow = WatchTowerAuditWorkflow(db=db, policy_set=default_policy_set)

    cid = "call-outbox-001"
    events = [
        make_event("ob-0", cid, 0, 0, EventType.CALL_STARTED, Actor.SYSTEM),
        make_event("ob-1", cid, 1, 1, EventType.IDENTITY_VERIFIED, Actor.SYSTEM),
        make_event("ob-2", cid, 2, 2, EventType.CALL_ENDED, Actor.SYSTEM),
    ]

    async with db.session() as session:
        repo = WatchTowerRepository(session)
        await repo.create_call(CallCreate(call_id=cid))
        ins, _, _, outbox_id = await repo.append_events_with_outbox(cid, events, idempotency_key="idem-1")
        assert ins == 3

    dispatcher = OutboxDispatcher(db=db, streams=streams)
    published = await dispatcher.dispatch_pending(batch_size=10)
    assert published == 1

    async def handle_call(call_id: str) -> str:
        res = await workflow.run_for_call(call_id)
        return str(res["final_status"])

    worker = AuditStreamWorker(db=db, streams=streams, handler=handle_call, max_retries=2)
    processed = await worker.process_once(count=10)
    assert processed == 1

    async with db.session() as session:
        row = (
            await session.execute(select(OutboxEventModel).where(OutboxEventModel.outbox_id == outbox_id))
        ).scalar_one()
        assert row.processing_status == ProcessingStatus.COMPLETED.value

    metrics = await collect_queue_metrics(streams)
    assert metrics["pending_messages"] == 0

    # Test DLQ on persistent handler failure
    cid_bad = "call-outbox-dlq"
    async with db.session() as session:
        repo = WatchTowerRepository(session)
        await repo.create_call(CallCreate(call_id=cid_bad))
        await repo.append_events_with_outbox(
            cid_bad,
            [make_event("dlq-0", cid_bad, 0, 0, EventType.CALL_STARTED, Actor.SYSTEM)],
            idempotency_key="idem-dlq",
        )
    await dispatcher.dispatch_pending(batch_size=10)

    async def failing_handler(_call_id: str) -> str:
        raise RuntimeError("Simulated worker failure")

    failing_worker = AuditStreamWorker(db=db, streams=streams, handler=failing_handler, max_retries=1)
    await failing_worker.process_once(count=10)
    assert await streams.stream_length(AUDIT_DLQ_STREAM) == 1

    # Test pending message recovery (XAUTOCLAIM)
    await streams.publish(AUDIT_STREAM, {"outbox_id": outbox_id, "call_id": cid})
    # Consume via raw streams without ACKing so it stays pending
    _ = await streams.consume("crashed-worker", AUDIT_STREAM, AUDIT_GROUP, count=1)
    assert await streams.pending_count(AUDIT_STREAM, AUDIT_GROUP) == 1
    recovery = StreamRecoveryService(streams=streams, worker=worker)
    reclaimed = await recovery.recover_abandoned(min_idle_ms=0, count=5)
    assert reclaimed == 1
    assert await streams.pending_count(AUDIT_STREAM, AUDIT_GROUP) == 0

    await redis_mgr.close()
    await db.dispose()


async def test_langgraph_checkpoint_interrupt_and_resume_across_restart(
    tmp_path: Path,
    default_policy_set: PolicySet,
) -> None:
    db = DatabaseManager(f"sqlite+aiosqlite:///{tmp_path / 'phase_c_lg.db'}")
    await db.create_tables()

    cid = "call-lg-indet"
    # Empty call -> INDETERMINATE -> triggers HUMAN_REVIEW interrupt
    async with db.session() as session:
        repo = WatchTowerRepository(session)
        await repo.create_call(CallCreate(call_id=cid))

    wf1 = WatchTowerAuditWorkflow(db=db, policy_set=default_policy_set)
    out1 = await wf1.run_for_call(cid, thread_id=f"audit-{cid}")
    assert out1["final_status"] == "INDETERMINATE"
    assert out1.get("workflow_status") is None
    snap1 = await wf1.graph.aget_state({"configurable": {"thread_id": f"audit-{cid}"}})
    assert snap1.next == ("HUMAN_REVIEW",)
    assert len(snap1.tasks[0].interrupts) == 1

    # Simulate worker restart with a brand-new WatchTowerAuditWorkflow instance
    wf2 = WatchTowerAuditWorkflow(db=db, policy_set=default_policy_set)
    resumed = await wf2.resume_review(
        thread_id=f"audit-{cid}",
        decision="MARK_INSUFFICIENT_EVIDENCE",
        explanation="Verified empty trace has insufficient evidence.",
        reviewer_id="reviewer-test",
    )
    assert resumed["workflow_status"] == "COMPLETED"
    assert resumed["review_decision"] == "MARK_INSUFFICIENT_EVIDENCE"
    assert resumed["regression_case_id"] == f"REG-AUTO-{cid}"

    await db.dispose()


async def test_phase_c_api_endpoints_and_human_review_auth(tmp_path: Path) -> None:
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'phase_c_api.db'}"
    app = create_app(
        settings=Settings(test_database_url=db_url, redis_url="memory://"),
        database_url_override=db_url,
        redis_url_override="memory://",
    )
    await app.state.db.create_tables()
    await app.state.redis_manager.connect()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        # Run demo to populate data
        r_demo = await client.post("/api/v1/demo/run")
        assert r_demo.status_code == 200

        assert (await client.get("/api/v1/dashboard/summary")).status_code == 200
        assert (await client.get("/api/v1/dashboard/activity")).status_code == 200
        assert (await client.get("/api/v1/audits")).status_code == 200
        assert (await client.get("/api/v1/comparisons")).status_code == 200
        assert (await client.get("/api/v1/scenarios")).status_code == 200
        assert (await client.get("/api/v1/regressions")).status_code == 200
        assert (await client.post("/api/v1/regressions/run")).json()["failed"] == 0
        assert (await client.get("/api/v1/system/health")).status_code == 200
        assert (await client.get("/api/v1/queue/status")).status_code == 200
        assert (await client.get("/api/v1/health/redis")).status_code == 200
        assert (await client.get("/api/v1/health/database")).json()["connected"] is True

        # Insert a synthetic disagreement row to test authorized human review endpoint
        async with app.state.db.session() as session:
            runs = (await session.execute(select(OutboxEventModel))).scalars().all()
            _ = runs
            session.add(
                DisagreementModel(
                    disagreement_id="dis-test-1",
                    run_id=r_demo.json()["results"][0]["run_id"],
                    call_id=r_demo.json()["results"][0]["call_id"],
                    policy_id="INV-001",
                    severity="CRITICAL",
                    engine_a_status="PASS",
                    engine_b_status="VIOLATION",
                    reason="Test disagreement for review auth",
                )
            )

        # Unauthorized without token -> 401
        r_unauth = await client.post(
            "/api/v1/disagreements/dis-test-1/review",
            json={"decision": "CONFIRM_ENGINE_B", "explanation": "Valid explanation", "create_regression": True},
        )
        assert r_unauth.status_code == 401

        # Authorized with demo token -> 200
        r_auth = await client.post(
            "/api/v1/disagreements/dis-test-1/review",
            headers={"X-Reviewer-Token": "watchtower-demo-reviewer-token"},
            json={"decision": "CONFIRM_ENGINE_B", "explanation": "Confirmed Engine B violation", "create_regression": True},
        )
        assert r_auth.status_code == 200
        assert r_auth.json()["decision"] == "CONFIRM_ENGINE_B"

        r_revs = await client.get("/api/v1/reviews")
        assert r_revs.status_code == 200
        assert r_revs.json()["total"] == 1

        # Verify summary range + new chart fields
        r_sum = await client.get("/api/v1/dashboard/summary?range=1h")
        assert r_sum.status_code == 200
        sum_body = r_sum.json()
        assert "violations_by_policy" in sum_body
        assert "agreement_vs_disagreement" in sum_body

        # Verify HTTP event ingestion creates an outbox record
        await client.post("/api/v1/calls", json={"call_id": "call-http-outbox"})
        r_ing = await client.post(
            "/api/v1/calls/call-http-outbox/events",
            json={"events": [make_event("ho-0", "call-http-outbox", 0, 0, EventType.CALL_STARTED, Actor.SYSTEM)]},
        )
        assert r_ing.status_code == 200
        async with app.state.db.session() as session:
            ob = (
                await session.execute(
                    select(OutboxEventModel).where(OutboxEventModel.call_id == "call-http-outbox")
                )
            ).scalar_one_or_none()
            assert ob is not None
            assert ob.processing_status == ProcessingStatus.ACCEPTED.value

    await app.state.redis_manager.close()
    await app.state.db.dispose()
