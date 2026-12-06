"""Integration tests for FastAPI endpoints, persistence, concurrency, and DB failures."""

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import OperationalError
from tests.conftest import make_event

from watchtower.config import Settings
from watchtower.domain.enums import Actor, EventType, FinalAuditStatus
from watchtower.main import create_app
from watchtower.persistence.repository import WatchTowerRepository


@pytest.fixture
async def async_client(tmp_path: Path) -> AsyncIterator[AsyncClient]:
    """Create a FastAPI app backed by an isolated async SQLite test DB."""
    db_file = tmp_path / "watchtower_test.db"
    db_url = f"sqlite+aiosqlite:///{db_file}"
    app = create_app(
        settings=Settings(test_database_url=db_url),
        database_url_override=db_url,
    )
    await app.state.db.create_tables()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
    await app.state.db.dispose()


async def test_health_and_policies_endpoints(async_client: AsyncClient) -> None:
    r1 = await async_client.get("/health")
    assert r1.status_code == 200
    assert r1.json()["status"] == "ok"

    r2 = await async_client.get("/api/v1/health")
    assert r2.status_code == 200
    assert r2.json()["policy_version"] == "1.0.0"

    r3 = await async_client.get("/api/v1/policies")
    assert r3.status_code == 200
    assert len(r3.json()["policy_set"]["policies"]) == 6


async def test_full_call_audit_lifecycle_and_idempotency(async_client: AsyncClient) -> None:
    call_id = "call-int-001"
    r_call = await async_client.post(
        "/api/v1/calls",
        json={"call_id": call_id, "customer_ref": "SYNTH-INT-1"},
    )
    assert r_call.status_code == 201

    events = [
        make_event("ei-0", call_id, 0, 0, EventType.CALL_STARTED, Actor.SYSTEM),
        make_event("ei-1", call_id, 1, 1, EventType.IDENTITY_VERIFIED, Actor.SYSTEM),
        make_event("ei-2", call_id, 2, 2, EventType.ACTION_AUTHORIZED, Actor.SYSTEM),
        make_event("ei-3", call_id, 3, 3, EventType.SENSITIVE_DATA_DISCLOSED, Actor.AI_AGENT),
        make_event("ei-4", call_id, 4, 4, EventType.CALL_ENDED, Actor.SYSTEM),
    ]
    r_ev1 = await async_client.post(f"/api/v1/calls/{call_id}/events", json={"events": events})
    assert r_ev1.status_code == 200
    assert r_ev1.json()["inserted_count"] == 5

    # Re-ingesting identical events must be idempotent
    r_ev2 = await async_client.post(f"/api/v1/calls/{call_id}/events", json={"events": events})
    assert r_ev2.status_code == 200
    assert r_ev2.json()["inserted_count"] == 0
    assert r_ev2.json()["deduplicated_count"] == 5

    r_audit = await async_client.post(f"/api/v1/audits/{call_id}/run")
    assert r_audit.status_code == 200
    audit_data = r_audit.json()
    assert audit_data["final_status"] == FinalAuditStatus.VERIFIED.value
    run_id = audit_data["run_id"]

    r_get = await async_client.get(f"/api/v1/audits/{run_id}")
    assert r_get.status_code == 200
    assert r_get.json()["run_id"] == run_id

    r_findings = await async_client.get(f"/api/v1/calls/{call_id}/findings")
    assert r_findings.status_code == 200
    assert r_findings.json()["total"] == 12  # 6 Engine A + 6 Engine B

    r_dis = await async_client.get("/api/v1/disagreements")
    assert r_dis.status_code == 200
    assert r_dis.json()["total"] == 0


async def test_demo_endpoint_runs_all_scenarios(async_client: AsyncClient) -> None:
    r = await async_client.post("/api/v1/demo/run")
    assert r.status_code == 200
    body = r.json()
    assert body["conversations_processed"] == 9
    assert body["all_matched_expected"] is True


async def test_concurrent_audit_requests(async_client: AsyncClient) -> None:
    call_ids = [f"call-conc-{i}" for i in range(5)]
    for cid in call_ids:
        await async_client.post("/api/v1/calls", json={"call_id": cid})
        await async_client.post(
            f"/api/v1/calls/{cid}/events",
            json={
                "events": [
                    make_event(f"{cid}-0", cid, 0, 0, EventType.CALL_STARTED, Actor.SYSTEM),
                    make_event(f"{cid}-1", cid, 1, 1, EventType.CALL_ENDED, Actor.SYSTEM),
                ]
            },
        )

    responses = await asyncio.gather(
        *(async_client.post(f"/api/v1/audits/{cid}/run") for cid in call_ids)
    )
    assert all(r.status_code == 200 for r in responses)
    run_ids = {r.json()["run_id"] for r in responses}
    assert len(run_ids) == 5


async def test_database_failure_does_not_return_pass(
    async_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    call_id = "call-dbfail"
    await async_client.post("/api/v1/calls", json={"call_id": call_id})
    await async_client.post(
        f"/api/v1/calls/{call_id}/events",
        json={
            "events": [
                make_event("df-0", call_id, 0, 0, EventType.CALL_STARTED, Actor.SYSTEM),
                make_event("df-1", call_id, 1, 1, EventType.CALL_ENDED, Actor.SYSTEM),
            ]
        },
    )

    async def broken_save(*_args: object, **_kwargs: object) -> None:
        raise OperationalError("SELECT 1", {}, Exception("Simulated DB outage"))

    monkeypatch.setattr(WatchTowerRepository, "save_audit_result", broken_save)

    r = await async_client.post(f"/api/v1/audits/{call_id}/run")
    assert r.status_code == 503
    assert "not recorded as PASS" in r.json()["detail"]
