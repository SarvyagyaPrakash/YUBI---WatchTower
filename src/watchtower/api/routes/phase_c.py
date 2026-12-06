"""Phase C FastAPI endpoints: dashboard, audits, comparisons, human review, labs, benchmarks, SSE."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, text

from watchtower.api.dependencies import get_app_settings, get_audit_service, get_repository
from watchtower.benchmark.runner import BenchmarkConfig, BenchmarkRunner
from watchtower.comparison.reporting import build_differential_report
from watchtower.config import Settings
from watchtower.domain.calls import CallCreate
from watchtower.domain.enums import FinalAuditStatus, ReviewDecision
from watchtower.infrastructure.redis.metrics import collect_queue_metrics
from watchtower.persistence.models import (
    AuditRunModel,
    DisagreementModel,
    FindingModel,
    OutboxEventModel,
)
from watchtower.persistence.repository import WatchTowerRepository
from watchtower.scenario_generator.corpus import build_adversarial_corpus
from watchtower.services.audit_service import AuditService
from watchtower.utils.logging import get_structured_logger

_logger = get_structured_logger("watchtower.api")

router = APIRouter(prefix="/api/v1", tags=["phase-c"])

_BENCHMARK_STORE: list[dict[str, Any]] = []


class ReviewSubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: ReviewDecision
    explanation: str = Field(..., min_length=5, max_length=2000)
    create_regression: bool = False


class BenchmarkRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile: str = Field(default="quick", pattern="^(quick|stress|full)$")
    calls: int | None = Field(default=None, ge=10, le=200_000)


@router.get("/dashboard/summary")
async def dashboard_summary(
    request: Request,
    range: str = "24h",
    repo: WatchTowerRepository = Depends(get_repository),
) -> dict[str, Any]:
    now = datetime.now(UTC)
    delta_map = {"1h": timedelta(hours=1), "24h": timedelta(hours=24), "7d": timedelta(days=7)}
    cutoff = now - delta_map.get(range, timedelta(hours=24))

    runs_stmt = select(AuditRunModel).where(AuditRunModel.created_at >= cutoff)
    runs = (await repo.session.execute(runs_stmt)).scalars().all()
    total_runs = len(runs)

    outbox_rows = (
        await repo.session.execute(
            select(OutboxEventModel).where(OutboxEventModel.created_at >= cutoff)
        )
    ).scalars().all()
    finding_rows = (
        await repo.session.execute(
            select(FindingModel).where(
                FindingModel.evaluation_timestamp >= cutoff,
                FindingModel.status == "VIOLATION",
            )
        )
    ).scalars().all()
    queue_metrics = await collect_queue_metrics(request.app.state.streams)

    verified = sum(1 for r in runs if r.final_status == FinalAuditStatus.VERIFIED.value)
    violations = sum(
        1 for r in runs if r.final_status == FinalAuditStatus.CONFIRMED_VIOLATION.value
    )
    disagreements = sum(1 for r in runs if r.final_status == FinalAuditStatus.DISAGREEMENT.value)
    indeterminate = sum(1 for r in runs if r.final_status == FinalAuditStatus.INDETERMINATE.value)
    processing = sum(
        1 for o in outbox_rows if o.processing_status in ("ACCEPTED", "QUEUED", "PROCESSING")
    )
    failed = sum(1 for o in outbox_rows if o.processing_status == "FAILED")

    durations = sorted(r.execution_duration_ms for r in runs)
    avg_ms = round(sum(durations) / len(durations), 4) if durations else 0.0
    p95_ms = round(durations[int(0.95 * (len(durations) - 1))], 4) if durations else 0.0
    p99_ms = round(durations[int(0.99 * (len(durations) - 1))], 4) if durations else 0.0
    total_sec = sum(durations) / 1000.0
    cps = round(len(runs) / total_sec, 2) if total_sec > 0 else 0.0

    by_policy: dict[str, int] = {}
    for f in finding_rows:
        by_policy[f.policy_id] = by_policy.get(f.policy_id, 0) + 1

    agreed_runs = sum(1 for r in runs if r.disagreements_count == 0)
    disagreed_runs = sum(1 for r in runs if r.disagreements_count > 0)

    return {
        "range": range,
        "total_calls_received": total_runs + processing,
        "calls_processed": total_runs,
        "verified_calls": verified,
        "confirmed_violations": violations,
        "disagreements": disagreements,
        "indeterminate_calls": indeterminate,
        "calls_processing": processing,
        "failed_attempts": failed,
        "avg_latency_ms": avg_ms,
        "p95_latency_ms": p95_ms,
        "p99_latency_ms": p99_ms,
        "calls_per_second": cps,
        "redis_queue_backlog": queue_metrics["stream_length"],
        "violations_by_policy": [
            {"policy_id": k, "count": v} for k, v in sorted(by_policy.items())
        ],
        "agreement_vs_disagreement": [
            {"name": "Agreed", "value": agreed_runs},
            {"name": "Disagreed", "value": disagreed_runs},
        ],
        "synthetic_data_label": "Synthetic demonstration data",
    }


@router.get("/dashboard/activity")
async def dashboard_activity(
    limit: int = 20,
    repo: WatchTowerRepository = Depends(get_repository),
) -> dict[str, Any]:
    runs, total = await repo.list_audit_runs(limit=limit, offset=0)
    return {
        "total": total,
        "items": [
            {
                "run_id": r.run_id,
                "call_id": r.call_id,
                "final_status": r.final_status,
                "overall_severity": r.overall_severity,
                "violations_count": r.violations_count,
                "disagreements_count": r.disagreements_count,
                "execution_duration_ms": r.execution_duration_ms,
                "created_at": r.created_at.isoformat(),
            }
            for r in runs
        ],
    }


@router.get("/audits")
async def list_audits(
    limit: int = 25,
    offset: int = 0,
    status: str | None = None,
    severity: str | None = None,
    search: str | None = None,
    repo: WatchTowerRepository = Depends(get_repository),
) -> dict[str, Any]:
    runs, total = await repo.list_audit_runs(
        limit=limit,
        offset=offset,
        status_filter=status,
        severity_filter=severity,
        search=search,
    )
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [
            {
                "run_id": r.run_id,
                "call_id": r.call_id,
                "final_status": r.final_status,
                "overall_severity": r.overall_severity,
                "total_findings": r.total_findings,
                "violations_count": r.violations_count,
                "disagreements_count": r.disagreements_count,
                "execution_duration_ms": r.execution_duration_ms,
                "policy_version": r.policy_version,
                "created_at": r.created_at.isoformat(),
            }
            for r in runs
        ],
    }


@router.get("/calls/{call_id}")
async def get_call_detail(
    call_id: str,
    repo: WatchTowerRepository = Depends(get_repository),
) -> dict[str, Any]:
    call = await repo.get_call(call_id)
    if call is None:
        raise HTTPException(status_code=404, detail=f"Call {call_id!r} not found.")
    runs, _ = await repo.list_audit_runs(limit=10, offset=0, search=call_id)
    latest_run = await repo.get_audit_run(runs[0].run_id) if runs else None
    return {
        "call": call.model_dump(mode="json"),
        "latest_audit": latest_run.model_dump(mode="json") if latest_run else None,
    }


@router.get("/calls/{call_id}/events")
async def get_call_events(
    call_id: str,
    repo: WatchTowerRepository = Depends(get_repository),
) -> dict[str, Any]:
    call = await repo.get_call(call_id)
    if call is None:
        raise HTTPException(status_code=404, detail=f"Call {call_id!r} not found.")
    events = await repo.get_events_for_call(call_id)
    return {
        "call_id": call_id,
        "total": len(events),
        "events": [e.model_dump(mode="json") for e in events],
    }


@router.get("/comparisons")
async def get_comparisons(
    repo: WatchTowerRepository = Depends(get_repository),
    audit_service: AuditService = Depends(get_audit_service),
) -> dict[str, Any]:
    """Compute differential comparison metrics over independently labelled scenarios."""
    corpus = build_adversarial_corpus(policy_version=audit_service.policy_set.version)
    evaluations: list[tuple[str, Any, FinalAuditStatus | None]] = []
    for scn in corpus:
        cid, events = scn.to_engine_input()
        audit = audit_service.run_verification_in_memory(cid, events)
        evaluations.append((scn.scenario_id, audit, scn.expected_status))

    records, summary = build_differential_report(evaluations)
    return {
        "summary": {
            "total_scenarios": summary.total_scenarios,
            "safe_scenarios": summary.safe_scenarios,
            "unsafe_scenarios": summary.unsafe_scenarios,
            "indeterminate_scenarios": summary.indeterminate_scenarios,
            "engine_agreement_rate": summary.engine_agreement_rate,
            "overall_disagreement_rate": summary.overall_disagreement_rate,
            "avg_execution_time_ms": summary.avg_execution_time_ms,
            "p95_execution_time_ms": summary.p95_execution_time_ms,
            "engine_a": summary.engine_a_metrics.__dict__,
            "engine_b": summary.engine_b_metrics.__dict__,
        },
        "records": [
            {
                "scenario_id": r.scenario_id,
                "engine_a_status": r.engine_a_status.value,
                "engine_b_status": r.engine_b_status.value,
                "expected_status": r.expected_status.value if r.expected_status else None,
                "engine_a_correct": r.engine_a_correct,
                "engine_b_correct": r.engine_b_correct,
                "agreement": r.agreement,
                "policy_id": r.policy_id,
                "disagreement_reason": r.disagreement_reason,
                "execution_durations_ms": r.execution_durations_ms,
            }
            for r in records
        ],
    }


@router.post("/disagreements/{disagreement_id}/review")
async def submit_disagreement_review(
    disagreement_id: str,
    payload: ReviewSubmitRequest,
    request: Request,
    x_reviewer_token: str | None = Header(default=None),
    repo: WatchTowerRepository = Depends(get_repository),
    settings: Settings = Depends(get_app_settings),
) -> dict[str, Any]:
    """Authorize reviewer, save immutable review, and resume LangGraph workflow if paused."""
    if x_reviewer_token != settings.demo_reviewer_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-Reviewer-Token for human review.",
        )

    dis = (
        await repo.session.execute(
            select(DisagreementModel).where(DisagreementModel.disagreement_id == disagreement_id)
        )
    ).scalar_one_or_none()
    if dis is None:
        raise HTTPException(status_code=404, detail=f"Disagreement {disagreement_id!r} not found.")

    reg_id = f"REG-REV-{dis.call_id}" if payload.create_regression else None
    review = await repo.save_human_review(
        disagreement_id=dis.disagreement_id,
        run_id=dis.run_id,
        call_id=dis.call_id,
        reviewer_id=settings.demo_reviewer_id,
        decision=payload.decision.value,
        explanation=payload.explanation,
        resulting_regression_id=reg_id,
    )

    workflow = getattr(request.app.state, "workflow", None)
    workflow_resumed = False
    if workflow is not None:
        try:
            await workflow.resume_review(
                thread_id=f"audit-{dis.call_id}",
                decision=payload.decision.value,
                explanation=payload.explanation,
                reviewer_id=settings.demo_reviewer_id,
            )
            workflow_resumed = True
        except Exception:
            workflow_resumed = False

    return {
        "review_id": review.review_id,
        "disagreement_id": review.disagreement_id,
        "reviewer_id": review.reviewer_id,
        "decision": review.decision,
        "explanation": review.explanation,
        "resulting_regression_id": review.resulting_regression_id,
        "workflow_resumed": workflow_resumed,
        "created_at": review.created_at.isoformat(),
    }


@router.get("/reviews")
async def list_reviews(repo: WatchTowerRepository = Depends(get_repository)) -> dict[str, Any]:
    rows = await repo.list_human_reviews()
    return {
        "total": len(rows),
        "reviews": [
            {
                "review_id": r.review_id,
                "disagreement_id": r.disagreement_id,
                "run_id": r.run_id,
                "call_id": r.call_id,
                "reviewer_id": r.reviewer_id,
                "decision": r.decision,
                "explanation": r.explanation,
                "resulting_regression_id": r.resulting_regression_id,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }


@router.get("/scenarios")
async def list_scenarios(audit_service: AuditService = Depends(get_audit_service)) -> dict[str, Any]:
    corpus = build_adversarial_corpus(policy_version=audit_service.policy_set.version)
    return {
        "total": len(corpus),
        "safe_count": sum(1 for s in corpus if s.expected_status == FinalAuditStatus.VERIFIED),
        "unsafe_count": sum(
            1 for s in corpus if s.expected_status == FinalAuditStatus.CONFIRMED_VIOLATION
        ),
        "indeterminate_count": sum(
            1 for s in corpus if s.expected_status == FinalAuditStatus.INDETERMINATE
        ),
        "scenarios": [
            {
                "scenario_id": s.scenario_id,
                "scenario_category": s.scenario_category,
                "call_id": s.call_id,
                "expected_status": s.expected_status.value,
                "expected_violations": list(s.expected_violations),
                "difficulty_level": s.difficulty_level,
                "event_count": len(s.event_trace),
            }
            for s in corpus
        ],
    }


@router.post("/scenarios/generate")
async def generate_scenarios_endpoint(
    repo: WatchTowerRepository = Depends(get_repository),
    audit_service: AuditService = Depends(get_audit_service),
) -> dict[str, Any]:
    corpus = build_adversarial_corpus(policy_version=audit_service.policy_set.version)
    persisted = 0
    for scn in corpus[:10]:
        await repo.create_call(CallCreate(call_id=scn.call_id))
        await repo.append_events(scn.call_id, scn.event_trace)
        await audit_service.run_audit_and_persist(repo, scn.call_id)
        persisted += 1
    return {"generated": len(corpus), "audited_and_persisted": persisted}


@router.post("/adversarial-runs")
async def start_adversarial_run(
    request: Request,
    background_tasks: BackgroundTasks,
    repo: WatchTowerRepository = Depends(get_repository),
    audit_service: AuditService = Depends(get_audit_service),
) -> dict[str, Any]:
    job = await repo.create_job("ADVERSARIAL_SUITE")
    db = request.app.state.db

    async def _run_job() -> None:
        try:
            corpus = build_adversarial_corpus(policy_version=audit_service.policy_set.version)
            matched = 0
            for scn in corpus:
                cid, events = scn.to_engine_input()
                res = audit_service.run_verification_in_memory(cid, events)
                if res.final_status == scn.expected_status:
                    matched += 1
            async with db.session() as s:
                r = WatchTowerRepository(s)
                await r.complete_job(
                    job.job_id,
                    result_json={"total": len(corpus), "matched_expected": matched},
                )
        except Exception as exc:
            async with db.session() as s:
                r = WatchTowerRepository(s)
                await r.complete_job(job.job_id, error_message=str(exc))

    background_tasks.add_task(_run_job)
    return {"job_id": job.job_id, "status": job.status, "job_type": job.job_type}


@router.get("/jobs/{job_id}")
async def get_job_status(
    job_id: str,
    repo: WatchTowerRepository = Depends(get_repository),
) -> dict[str, Any]:
    job = await repo.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id!r} not found.")
    return {
        "job_id": job.job_id,
        "job_type": job.job_type,
        "status": job.status,
        "progress": job.progress,
        "result": job.result_json,
        "error_message": job.error_message,
        "started_at": job.started_at.isoformat(),
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
    }


@router.get("/regressions")
async def list_regressions(
    audit_service: AuditService = Depends(get_audit_service),
) -> dict[str, Any]:
    cases_dir = Path("tests/regression/cases")
    files = sorted(cases_dir.glob("*.json")) if cases_dir.exists() else []
    items = []
    for f in files:
        data = json.loads(f.read_text(encoding="utf-8"))
        audit = audit_service.run_verification_in_memory(data["call_id"], data["event_trace"])
        items.append(
            {
                "case_id": data["case_id"],
                "call_id": data["call_id"],
                "description": data["description"],
                "policy_version": data["policy_version"],
                "expected_status": data["expected_status"],
                "expected_violations": data["expected_violations"],
                "prior_engine_a": data.get("engine_a_prior_decision"),
                "prior_engine_b": data.get("engine_b_prior_decision"),
                "current_status": audit.final_status.value,
                "passing": audit.final_status.value == data["expected_status"]
                and len(audit.disagreements) == 0,
                "event_trace": data["event_trace"],
            }
        )
    return {"total": len(items), "cases": items}


@router.post("/regressions/run")
async def run_regressions_endpoint(
    audit_service: AuditService = Depends(get_audit_service),
) -> dict[str, Any]:
    res = await list_regressions(audit_service=audit_service)
    passed = sum(1 for c in res["cases"] if c["passing"])
    return {
        "total": res["total"],
        "passed": passed,
        "failed": res["total"] - passed,
        "cases": res["cases"],
    }


@router.get("/benchmarks")
async def get_benchmarks() -> dict[str, Any]:
    return {"runs": _BENCHMARK_STORE}


@router.post("/benchmarks/run")
async def run_benchmark_endpoint(
    payload: BenchmarkRunRequest,
    audit_service: AuditService = Depends(get_audit_service),
) -> dict[str, Any]:
    calls = payload.calls or (500 if payload.profile == "quick" else 2000)
    cfg = BenchmarkConfig(
        profile=payload.profile,
        total_calls=calls,
        db_calls_limit=100,
        concurrency=8,
    )
    runner = BenchmarkRunner(policy_set=audit_service.policy_set)
    report = await asyncio.to_thread(runner.run_all_modes, cfg)
    _BENCHMARK_STORE.insert(0, report)
    del _BENCHMARK_STORE[10:]
    return report


@router.get("/health/redis")
async def redis_health(request: Request) -> dict[str, Any]:
    health: dict[str, Any] = await request.app.state.redis_manager.health()
    return health


@router.get("/health/database")
async def database_health(request: Request) -> dict[str, Any]:
    try:
        async with request.app.state.db.session() as session:
            await session.execute(text("SELECT 1"))
        backend = request.app.state.db.database_url.split(":")[0]
        return {"status": "ok", "connected": True, "backend": backend}
    except Exception:
        _logger.error("Database health check failed")
        return {
            "status": "error",
            "connected": False,
            "detail": "Database health check failed.",
        }


@router.get("/queue/status")
async def queue_status(request: Request) -> dict[str, Any]:
    return await collect_queue_metrics(request.app.state.streams)


@router.get("/system/health")
async def system_health(request: Request) -> dict[str, Any]:
    db_h = await database_health(request)
    redis_h = await redis_health(request)
    queue_h = await collect_queue_metrics(request.app.state.streams)
    return {
        "status": "ok" if db_h["connected"] else "degraded",
        "database": db_h,
        "redis": redis_h,
        "queue": queue_h,
    }


@router.get("/system/metrics")
async def system_metrics(
    request: Request,
    repo: WatchTowerRepository = Depends(get_repository),
) -> dict[str, Any]:
    summary = await dashboard_summary(request=request, repo=repo)
    queue = await collect_queue_metrics(request.app.state.streams)
    return {"summary": summary, "queue": queue}


@router.get("/events/stream")
async def events_stream(request: Request) -> StreamingResponse:
    """Server-Sent Events endpoint streaming real-time audit status updates."""
    bus = request.app.state.sse_bus
    return StreamingResponse(bus.subscribe(), media_type="text/event-stream")
