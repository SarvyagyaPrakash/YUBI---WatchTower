"""Call ingestion, differential audit execution, findings, disagreements, and demo routes."""

from time import perf_counter

from fastapi import APIRouter, Depends, HTTPException, status

from watchtower.api.dependencies import (
    get_app_settings,
    get_audit_service,
    get_repository,
)
from watchtower.api.schemas import (
    AuditRunRequest,
    CallCreateResponse,
    DemoRunItem,
    DemoRunResponse,
    DisagreementsListResponse,
    EventIngestRequest,
    EventIngestResponse,
    FindingsListResponse,
)
from watchtower.config import Settings
from watchtower.domain.calls import CallCreate
from watchtower.domain.enums import IntegrityIssueType
from watchtower.domain.results import AuditResult
from watchtower.persistence.repository import WatchTowerRepository
from watchtower.services.audit_service import AuditService
from watchtower.simulator.scenarios import build_default_scenarios

router = APIRouter(prefix="/api/v1", tags=["audits"])


@router.post(
    "/calls",
    response_model=CallCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_call(
    payload: CallCreate,
    repo: WatchTowerRepository = Depends(get_repository),
) -> CallCreateResponse:
    """Register a voice-agent call for verification."""
    call = await repo.create_call(payload)
    return CallCreateResponse(call=call)


@router.post("/calls/{call_id}/events", response_model=EventIngestResponse)
async def ingest_call_events(
    call_id: str,
    payload: EventIngestRequest,
    repo: WatchTowerRepository = Depends(get_repository),
) -> EventIngestResponse:
    """Ingest structured conversation events for a call."""
    call = await repo.get_call(call_id)
    if call is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Call {call_id!r} not found. Create the call before ingesting events.",
        )

    inserted, deduplicated, issues, _outbox_id = await repo.append_events_with_outbox(
        call_id, payload.events
    )
    return EventIngestResponse(
        call_id=call_id,
        inserted_count=inserted,
        deduplicated_count=deduplicated,
        integrity_issues=issues,
    )


@router.post("/audits/{call_id}/run", response_model=AuditResult)
async def run_audit(
    call_id: str,
    body: AuditRunRequest | None = None,
    repo: WatchTowerRepository = Depends(get_repository),
    audit_service: AuditService = Depends(get_audit_service),
) -> AuditResult:
    """Run Engine A, Engine B, and differential comparison for a call and persist results."""
    call = await repo.get_call(call_id)
    if call is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Call {call_id!r} not found.",
        )

    preexisting = body.preexisting_issues if body else []
    return await audit_service.run_audit_and_persist(
        repo=repo,
        call_id=call_id,
        preexisting_issues=preexisting,
    )


@router.get("/audits/{run_id}", response_model=AuditResult)
async def get_audit(
    run_id: str,
    repo: WatchTowerRepository = Depends(get_repository),
) -> AuditResult:
    """Retrieve a persisted differential audit run by run_id."""
    audit = await repo.get_audit_run(run_id)
    if audit is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Audit run {run_id!r} not found.",
        )
    return audit


@router.get("/calls/{call_id}/findings", response_model=FindingsListResponse)
async def get_call_findings(
    call_id: str,
    repo: WatchTowerRepository = Depends(get_repository),
) -> FindingsListResponse:
    """List all verification findings recorded for a call."""
    call = await repo.get_call(call_id)
    if call is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Call {call_id!r} not found.",
        )
    findings = await repo.get_findings_for_call(call_id)
    return FindingsListResponse(call_id=call_id, total=len(findings), findings=findings)


@router.get("/disagreements", response_model=DisagreementsListResponse)
async def list_disagreements(
    limit: int = 100,
    repo: WatchTowerRepository = Depends(get_repository),
) -> DisagreementsListResponse:
    """List flagged disagreements between Engine A and Engine B."""
    disagreements = await repo.list_disagreements(limit=limit)
    return DisagreementsListResponse(total=len(disagreements), disagreements=disagreements)


@router.post("/demo/run", response_model=DemoRunResponse)
async def run_demo(
    repo: WatchTowerRepository = Depends(get_repository),
    audit_service: AuditService = Depends(get_audit_service),
    settings: Settings = Depends(get_app_settings),
) -> DemoRunResponse:
    """Run all synthetic simulator scenarios end-to-end and persist results."""
    t0 = perf_counter()
    scenarios = build_default_scenarios()
    items: list[DemoRunItem] = []
    audits: list[AuditResult] = []

    for scn in scenarios:
        await repo.create_call(
            CallCreate(
                call_id=scn.call_id,
                agent_id="synthetic-voice-agent-v1",
                customer_ref=f"SYNTH-{scn.scenario_id}",
                metadata={"scenario_id": scn.scenario_id, "title": scn.title},
            )
        )
        await repo.save_scenario(
            scenario_id=scn.scenario_id,
            call_id=scn.call_id,
            title=scn.title,
            description=scn.description,
            expected_final_status=scn.expected_outcome.expected_final_status,
            expected_policy_statuses={
                k: v.value for k, v in scn.expected_outcome.expected_policy_statuses.items()
            },
            dataset_version=settings.dataset_version,
        )
        _, _, issues = await repo.append_events(scn.call_id, scn.raw_events)

        # Also detect conflicting sequence numbers across stored/incoming events via normalizer
        audit = await audit_service.run_audit_and_persist(
            repo=repo,
            call_id=scn.call_id,
            preexisting_issues=[
                i for i in issues if i.issue_type != IntegrityIssueType.DUPLICATE_EVENT_CONFLICT
            ]
            + [i for i in issues if i.issue_type == IntegrityIssueType.DUPLICATE_EVENT_CONFLICT],
        )
        audits.append(audit)
        items.append(
            DemoRunItem(
                scenario_id=scn.scenario_id,
                title=scn.title,
                call_id=scn.call_id,
                run_id=audit.run_id,
                final_status=audit.final_status.value,
                expected_final_status=scn.expected_outcome.expected_final_status.value,
                matches_expected=(
                    audit.final_status == scn.expected_outcome.expected_final_status
                ),
                violations_count=audit.violations_count,
                disagreements_count=len(audit.disagreements),
                execution_duration_ms=audit.execution_duration_ms,
            )
        )

    total_ms = round((perf_counter() - t0) * 1000.0, 4)
    return DemoRunResponse(
        conversations_processed=len(items),
        all_matched_expected=all(i.matches_expected for i in items),
        total_execution_time_ms=total_ms,
        results=items,
        audit_results=audits,
    )
