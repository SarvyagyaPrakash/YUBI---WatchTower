"""Concurrency and data-consistency integration tests."""

import asyncio
from pathlib import Path

from watchtower.domain.calls import CallCreate
from watchtower.domain.enums import Actor, EventType, FinalAuditStatus, IntegrityIssueType
from watchtower.domain.policies import PolicySet
from watchtower.persistence.database import DatabaseManager
from watchtower.persistence.repository import WatchTowerRepository
from watchtower.scenario_generator.strategies import build_raw_event
from watchtower.services.audit_service import AuditService


async def test_concurrent_calls_isolation_and_failure_containment(
    tmp_path: Path,
    default_policy_set: PolicySet,
) -> None:
    """Verify concurrent processing isolates calls, deduplicates retries, and contains failures."""
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'conc.db'}"
    db = DatabaseManager(db_url)
    await db.create_tables()
    service = AuditService(policy_set=default_policy_set)

    async def process_good_call(idx: int) -> FinalAuditStatus:
        cid = f"conc-good-{idx}"
        events = [
            build_raw_event(f"{cid}-0", cid, 0, 0, EventType.CALL_STARTED, Actor.SYSTEM),
            build_raw_event(f"{cid}-1", cid, 1, 1, EventType.IDENTITY_VERIFIED, Actor.SYSTEM),
            build_raw_event(f"{cid}-2", cid, 2, 2, EventType.CALL_ENDED, Actor.SYSTEM),
        ]
        async with db.session() as session:
            repo = WatchTowerRepository(session)
            await repo.create_call(CallCreate(call_id=cid))
            # Deliver events twice concurrently/repeatedly to verify idempotency
            inserted1, dedup1, issues1 = await repo.append_events(cid, events)
            inserted2, dedup2, issues2 = await repo.append_events(cid, events)
            assert inserted1 == 3 and dedup1 == 0 and issues1 == []
            assert inserted2 == 0 and dedup2 == 3 and issues2 == []
            audit = await service.run_audit_and_persist(repo, cid)
            return audit.final_status

    async def process_bad_call() -> FinalAuditStatus:
        cid = "conc-bad-conflict"
        ev1 = build_raw_event("cb-1", cid, 1, 1, EventType.CALL_STARTED, Actor.SYSTEM)
        ev1_conflict = build_raw_event("cb-1", cid, 1, 1, EventType.IDENTITY_VERIFIED, Actor.SYSTEM)
        async with db.session() as session:
            repo = WatchTowerRepository(session)
            await repo.create_call(CallCreate(call_id=cid))
            _, _, issues = await repo.append_events(cid, [ev1, ev1_conflict])
            assert any(
                i.issue_type == IntegrityIssueType.DUPLICATE_EVENT_CONFLICT for i in issues
            )
            audit = await service.run_audit_and_persist(repo, cid, preexisting_issues=issues)
            return audit.final_status

    results = await asyncio.gather(
        *(process_good_call(i) for i in range(6)),
        process_bad_call(),
    )
    await db.dispose()

    assert results[:6] == [FinalAuditStatus.VERIFIED] * 6
    assert results[6] == FinalAuditStatus.INDETERMINATE
