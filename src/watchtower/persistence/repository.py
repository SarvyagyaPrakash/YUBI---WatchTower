"""Repository layer for transactional persistence of WatchTower entities."""

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from watchtower.domain.calls import CallCreate, CallRecord
from watchtower.domain.enums import (
    Actor,
    EventSource,
    EventType,
    FinalAuditStatus,
    FindingStatus,
    IntegrityIssueType,
    Severity,
)
from watchtower.domain.events import ConversationEvent, IngestionIssue, TranscriptAnnotation
from watchtower.domain.findings import Finding
from watchtower.domain.policies import PolicySet
from watchtower.domain.results import AuditResult, CheckerResult, DisagreementRecord
from watchtower.ingestion.ingestor import EventIngestor
from watchtower.persistence.models import (
    AsyncJobModel,
    AuditRunModel,
    CallModel,
    CheckerResultModel,
    ConversationEventModel,
    DisagreementModel,
    FindingModel,
    HumanReviewModel,
    OutboxEventModel,
    PolicyDefinitionModel,
    ScenarioModel,
)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


class WatchTowerRepository:
    """Async repository encapsulating all database reads and writes."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_call(self, call: CallCreate) -> CallRecord:
        """Create or return an existing call record."""
        existing = await self.session.get(CallModel, call.call_id)
        if existing is None:
            model = CallModel(
                call_id=call.call_id,
                agent_id=call.agent_id,
                customer_ref=call.customer_ref,
                channel=call.channel,
                metadata_json=call.metadata,
            )
            self.session.add(model)
            await self.session.flush()
            return CallRecord(
                call_id=model.call_id,
                agent_id=model.agent_id,
                customer_ref=model.customer_ref,
                channel=model.channel,
                metadata=model.metadata_json,
                created_at=_ensure_utc(model.created_at),
            )
        return CallRecord(
            call_id=existing.call_id,
            agent_id=existing.agent_id,
            customer_ref=existing.customer_ref,
            channel=existing.channel,
            metadata=existing.metadata_json,
            created_at=_ensure_utc(existing.created_at),
        )

    async def get_call(self, call_id: str) -> CallRecord | None:
        """Fetch a call by call_id."""
        model = await self.session.get(CallModel, call_id)
        if model is None:
            return None
        return CallRecord(
            call_id=model.call_id,
            agent_id=model.agent_id,
            customer_ref=model.customer_ref,
            channel=model.channel,
            metadata=model.metadata_json,
            created_at=_ensure_utc(model.created_at),
        )

    async def append_events(
        self,
        call_id: str,
        raw_events: Sequence[dict[str, Any] | ConversationEvent],
    ) -> tuple[int, int, list[IngestionIssue]]:
        """Persist valid events idempotently; return (inserted, deduplicated, issues)."""
        valid_events, issues = EventIngestor.ingest_raw(call_id, raw_events)
        inserted = 0
        deduplicated = 0

        for event in valid_events:
            stmt = select(ConversationEventModel).where(
                ConversationEventModel.event_id == event.event_id
            )
            result = await self.session.execute(stmt)
            existing = result.scalar_one_or_none()

            if existing is not None:
                existing_domain = self._event_model_to_domain(existing)
                if existing_domain.canonical_content_dict() == event.canonical_content_dict():
                    deduplicated += 1
                else:
                    issues.append(
                        IngestionIssue(
                            issue_type=IntegrityIssueType.DUPLICATE_EVENT_CONFLICT,
                            message=(
                                f"Duplicate event_id {event.event_id!r} conflicts with stored event."
                            ),
                            event_id=event.event_id,
                            sequence_number=event.sequence_number,
                        )
                    )
                continue

            model = ConversationEventModel(
                event_id=event.event_id,
                call_id=event.call_id,
                sequence_number=event.sequence_number,
                occurred_at=event.occurred_at,
                event_type=event.event_type.value,
                actor=event.actor.value,
                payload_json=event.payload,
                schema_version=event.schema_version,
                source=event.source.value,
                transcript_text=event.transcript_text,
                annotations_json=[a.model_dump(mode="json") for a in event.annotations],
            )
            self.session.add(model)
            await self.session.flush()
            inserted += 1

        return inserted, deduplicated, issues

    async def append_events_with_outbox(
        self,
        call_id: str,
        raw_events: Sequence[dict[str, Any] | ConversationEvent],
        idempotency_key: str | None = None,
    ) -> tuple[int, int, list[IngestionIssue], str]:
        """Store events AND an outbox record in the same transaction."""
        inserted, deduplicated, issues = await self.append_events(call_id, raw_events)
        idem = idempotency_key or f"audit:{call_id}:{uuid4()}"
        existing_outbox = (
            await self.session.execute(
                select(OutboxEventModel).where(OutboxEventModel.idempotency_key == idem)
            )
        ).scalar_one_or_none()
        if existing_outbox is not None:
            return inserted, deduplicated, issues, existing_outbox.outbox_id

        outbox_id = f"outbox-{uuid4()}"
        self.session.add(
            OutboxEventModel(
                outbox_id=outbox_id,
                call_id=call_id,
                event_type="AUDIT_REQUESTED",
                payload_json={"call_id": call_id, "inserted_count": inserted},
                idempotency_key=idem,
                processing_status="ACCEPTED",
            )
        )
        await self.session.flush()
        return inserted, deduplicated, issues, outbox_id

    async def list_audit_runs(
        self,
        limit: int = 50,
        offset: int = 0,
        status_filter: str | None = None,
        severity_filter: str | None = None,
        search: str | None = None,
    ) -> tuple[list[AuditRunModel], int]:
        """List paginated audit runs with optional filters."""
        stmt = select(AuditRunModel)
        if status_filter:
            stmt = stmt.where(AuditRunModel.final_status == status_filter)
        if severity_filter:
            stmt = stmt.where(AuditRunModel.overall_severity == severity_filter)
        if search:
            stmt = stmt.where(AuditRunModel.call_id.ilike(f"%{search}%"))
        all_rows = (await self.session.execute(stmt.order_by(desc(AuditRunModel.created_at)))).scalars().all()
        total = len(all_rows)
        return list(all_rows[offset : offset + limit]), total

    async def list_scenarios(self) -> list[ScenarioModel]:
        """Return stored synthetic scenarios."""
        rows = (await self.session.execute(select(ScenarioModel).order_by(ScenarioModel.scenario_id.asc()))).scalars().all()
        return list(rows)

    async def save_human_review(
        self,
        disagreement_id: str,
        run_id: str,
        call_id: str,
        reviewer_id: str,
        decision: str,
        explanation: str,
        resulting_regression_id: str | None = None,
    ) -> HumanReviewModel:
        """Persist an immutable human review decision."""
        review = HumanReviewModel(
            review_id=f"rev-{uuid4()}",
            disagreement_id=disagreement_id,
            run_id=run_id,
            call_id=call_id,
            reviewer_id=reviewer_id,
            decision=decision,
            explanation=explanation,
            resulting_regression_id=resulting_regression_id,
        )
        self.session.add(review)
        await self.session.flush()
        return review

    async def list_human_reviews(self, limit: int = 100) -> list[HumanReviewModel]:
        """List human review history."""
        rows = (
            await self.session.execute(
                select(HumanReviewModel).order_by(desc(HumanReviewModel.created_at)).limit(limit)
            )
        ).scalars().all()
        return list(rows)

    async def create_job(self, job_type: str) -> AsyncJobModel:
        """Create an async laboratory or benchmark job."""
        job = AsyncJobModel(
            job_id=f"job-{uuid4()}",
            job_type=job_type,
            status="RUNNING",
            progress=None,
        )
        self.session.add(job)
        await self.session.flush()
        return job

    async def complete_job(
        self,
        job_id: str,
        result_json: dict[str, Any] | None = None,
        error_message: str | None = None,
    ) -> None:
        """Mark an async job COMPLETED or FAILED."""
        job = (
            await self.session.execute(select(AsyncJobModel).where(AsyncJobModel.job_id == job_id))
        ).scalar_one_or_none()
        if job is not None:
            job.status = "FAILED" if error_message else "COMPLETED"
            job.progress = 1.0 if not error_message else None
            job.result_json = result_json
            job.error_message = error_message
            job.completed_at = datetime.now(UTC)
            await self.session.flush()

    async def get_job(self, job_id: str) -> AsyncJobModel | None:
        """Fetch an async job by job_id."""
        return (
            await self.session.execute(select(AsyncJobModel).where(AsyncJobModel.job_id == job_id))
        ).scalar_one_or_none()

    async def get_events_for_call(self, call_id: str) -> list[ConversationEvent]:
        """Load stored events for a call ordered by sequence_number."""
        stmt = (
            select(ConversationEventModel)
            .where(ConversationEventModel.call_id == call_id)
            .order_by(
                ConversationEventModel.sequence_number.asc(),
                ConversationEventModel.occurred_at.asc(),
                ConversationEventModel.event_id.asc(),
            )
        )
        result = await self.session.execute(stmt)
        return [self._event_model_to_domain(row) for row in result.scalars().all()]

    async def save_policy_set(self, policy_set: PolicySet) -> None:
        """Persist policy definitions idempotently and concurrency-safely."""
        for policy in policy_set.policies:
            stmt = select(PolicyDefinitionModel).where(
                PolicyDefinitionModel.policy_id == policy.policy_id,
                PolicyDefinitionModel.version == policy.version,
            )
            existing = (await self.session.execute(stmt)).scalar_one_or_none()
            if existing is None:
                try:
                    async with self.session.begin_nested():
                        self.session.add(
                            PolicyDefinitionModel(
                                policy_id=policy.policy_id,
                                name=policy.name,
                                description=policy.description,
                                version=policy.version,
                                severity=policy.severity.value,
                                rule_type=policy.rule_type.value,
                                enabled=policy.enabled,
                                condition_json=policy.condition.model_dump(mode="json"),
                            )
                        )
                        await self.session.flush()
                except IntegrityError:
                    # Another concurrent transaction inserted the same (policy_id, version)
                    pass

    async def save_audit_result(self, audit: AuditResult) -> None:
        """Transactionally persist an AuditResult, checker results, findings, and disagreements."""
        run_model = AuditRunModel(
            run_id=audit.run_id,
            call_id=audit.call_id,
            final_status=audit.final_status.value,
            overall_severity=audit.overall_severity.value,
            total_findings=audit.total_findings,
            violations_count=audit.violations_count,
            disagreements_count=len(audit.disagreements),
            execution_duration_ms=audit.execution_duration_ms,
            policy_version=audit.policy_version,
            dataset_version=audit.dataset_version,
            created_at=audit.created_at,
        )
        self.session.add(run_model)
        await self.session.flush()

        for checker_res in (audit.engine_a_result, audit.engine_b_result):
            self.session.add(
                CheckerResultModel(
                    run_id=audit.run_id,
                    call_id=audit.call_id,
                    checker_id=checker_res.checker_id,
                    policy_version=checker_res.policy_version,
                    execution_duration_ms=checker_res.execution_duration_ms,
                    error_message=checker_res.error_message,
                    evaluated_at=checker_res.evaluated_at,
                )
            )
            for finding in checker_res.findings:
                self.session.add(
                    FindingModel(
                        finding_id=finding.finding_id,
                        run_id=audit.run_id,
                        call_id=finding.call_id,
                        policy_id=finding.policy_id,
                        checker_id=finding.checker_id,
                        status=finding.status.value,
                        severity=finding.severity.value,
                        explanation=finding.explanation,
                        evidence_event_ids_json=finding.evidence_event_ids,
                        policy_version=finding.policy_version,
                        evaluation_timestamp=finding.evaluation_timestamp,
                    )
                )

        for disagreement in audit.disagreements:
            self.session.add(
                DisagreementModel(
                    disagreement_id=disagreement.disagreement_id,
                    run_id=audit.run_id,
                    call_id=disagreement.call_id,
                    policy_id=disagreement.policy_id,
                    severity=disagreement.severity.value,
                    engine_a_status=(
                        disagreement.engine_a_status.value
                        if disagreement.engine_a_status
                        else None
                    ),
                    engine_b_status=(
                        disagreement.engine_b_status.value
                        if disagreement.engine_b_status
                        else None
                    ),
                    engine_a_explanation=disagreement.engine_a_explanation,
                    engine_b_explanation=disagreement.engine_b_explanation,
                    reason=disagreement.reason,
                    created_at=disagreement.created_at,
                )
            )
        await self.session.flush()

    async def get_audit_run(self, run_id: str) -> AuditResult | None:
        """Reconstruct a full AuditResult by run_id."""
        stmt = select(AuditRunModel).where(AuditRunModel.run_id == run_id)
        run_model = (await self.session.execute(stmt)).scalar_one_or_none()
        if run_model is None:
            return None

        checkers_stmt = select(CheckerResultModel).where(CheckerResultModel.run_id == run_id)
        checker_rows = (await self.session.execute(checkers_stmt)).scalars().all()

        findings_stmt = select(FindingModel).where(FindingModel.run_id == run_id)
        finding_rows = (await self.session.execute(findings_stmt)).scalars().all()

        dis_stmt = select(DisagreementModel).where(DisagreementModel.run_id == run_id)
        dis_rows = (await self.session.execute(dis_stmt)).scalars().all()

        findings_by_checker: dict[str, list[Finding]] = {}
        for row in finding_rows:
            findings_by_checker.setdefault(row.checker_id, []).append(
                self._finding_model_to_domain(row)
            )

        checker_map: dict[str, CheckerResult] = {}
        for c_row in checker_rows:
            checker_map[c_row.checker_id] = CheckerResult(
                checker_id=c_row.checker_id,
                call_id=c_row.call_id,
                policy_version=c_row.policy_version,
                findings=findings_by_checker.get(c_row.checker_id, []),
                execution_duration_ms=c_row.execution_duration_ms,
                error_message=c_row.error_message,
                evaluated_at=_ensure_utc(c_row.evaluated_at),
            )

        engine_a = checker_map.get(
            "engine_a_declarative",
            CheckerResult(
                checker_id="engine_a_declarative",
                call_id=run_model.call_id,
                policy_version=run_model.policy_version,
            ),
        )
        engine_b = checker_map.get(
            "engine_b_state_machine",
            CheckerResult(
                checker_id="engine_b_state_machine",
                call_id=run_model.call_id,
                policy_version=run_model.policy_version,
            ),
        )

        disagreements = [self._disagreement_model_to_domain(d) for d in dis_rows]

        return AuditResult(
            run_id=run_model.run_id,
            call_id=run_model.call_id,
            engine_a_result=engine_a,
            engine_b_result=engine_b,
            final_status=FinalAuditStatus(run_model.final_status),
            overall_severity=Severity(run_model.overall_severity),
            total_findings=run_model.total_findings,
            violations_count=run_model.violations_count,
            disagreements=disagreements,
            execution_duration_ms=run_model.execution_duration_ms,
            policy_version=run_model.policy_version,
            dataset_version=run_model.dataset_version,
            created_at=_ensure_utc(run_model.created_at),
        )

    async def get_findings_for_call(self, call_id: str) -> list[Finding]:
        """List all findings recorded for a call_id."""
        stmt = (
            select(FindingModel)
            .where(FindingModel.call_id == call_id)
            .order_by(FindingModel.evaluation_timestamp.desc(), FindingModel.policy_id.asc())
        )
        rows = (await self.session.execute(stmt)).scalars().all()
        return [self._finding_model_to_domain(r) for r in rows]

    async def list_disagreements(self, limit: int = 100) -> list[DisagreementRecord]:
        """List recorded engine disagreements."""
        stmt = (
            select(DisagreementModel)
            .order_by(DisagreementModel.created_at.desc())
            .limit(limit)
        )
        rows = (await self.session.execute(stmt)).scalars().all()
        return [self._disagreement_model_to_domain(r) for r in rows]

    async def save_scenario(
        self,
        scenario_id: str,
        call_id: str,
        title: str,
        description: str,
        expected_final_status: FinalAuditStatus,
        expected_policy_statuses: dict[str, str],
        dataset_version: str,
    ) -> None:
        """Persist synthetic scenario metadata and expected outcomes."""
        stmt = select(ScenarioModel).where(ScenarioModel.scenario_id == scenario_id)
        existing = (await self.session.execute(stmt)).scalar_one_or_none()
        if existing is None:
            self.session.add(
                ScenarioModel(
                    scenario_id=scenario_id,
                    call_id=call_id,
                    title=title,
                    description=description,
                    expected_final_status=expected_final_status.value,
                    expected_policy_statuses_json=expected_policy_statuses,
                    dataset_version=dataset_version,
                )
            )
            await self.session.flush()

    @staticmethod
    def _event_model_to_domain(row: ConversationEventModel) -> ConversationEvent:
        annotations = [TranscriptAnnotation.model_validate(a) for a in row.annotations_json]
        return ConversationEvent(
            event_id=row.event_id,
            call_id=row.call_id,
            sequence_number=row.sequence_number,
            occurred_at=_ensure_utc(row.occurred_at),
            event_type=EventType(row.event_type),
            actor=Actor(row.actor),
            payload=row.payload_json,
            schema_version=row.schema_version,
            source=EventSource(row.source),
            transcript_text=row.transcript_text,
            annotations=annotations,
        )

    @staticmethod
    def _finding_model_to_domain(row: FindingModel) -> Finding:
        return Finding(
            finding_id=row.finding_id,
            call_id=row.call_id,
            policy_id=row.policy_id,
            checker_id=row.checker_id,
            status=FindingStatus(row.status),
            severity=Severity(row.severity),
            explanation=row.explanation,
            evidence_event_ids=row.evidence_event_ids_json,
            policy_version=row.policy_version,
            evaluation_timestamp=_ensure_utc(row.evaluation_timestamp),
        )

    @staticmethod
    def _disagreement_model_to_domain(row: DisagreementModel) -> DisagreementRecord:
        return DisagreementRecord(
            disagreement_id=row.disagreement_id,
            call_id=row.call_id,
            run_id=row.run_id,
            policy_id=row.policy_id,
            severity=Severity(row.severity),
            engine_a_status=(
                FindingStatus(row.engine_a_status) if row.engine_a_status else None
            ),
            engine_b_status=(
                FindingStatus(row.engine_b_status) if row.engine_b_status else None
            ),
            engine_a_explanation=row.engine_a_explanation,
            engine_b_explanation=row.engine_b_explanation,
            reason=row.reason,
            created_at=_ensure_utc(row.created_at),
        )
