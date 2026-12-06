"""Service layer orchestrating normalization, dual engines, comparison, and persistence."""

from collections.abc import Sequence
from time import perf_counter
from typing import Any, Protocol
from uuid import uuid4

from watchtower.comparison.comparator import DifferentialComparator
from watchtower.domain.enums import FindingStatus
from watchtower.domain.events import ConversationEvent, IngestionIssue, NormalizedTrace
from watchtower.domain.findings import Finding
from watchtower.domain.policies import PolicySet
from watchtower.domain.results import AuditResult, CheckerResult
from watchtower.engines.engine_a.evaluator import EngineADeclarativeEvaluator
from watchtower.engines.engine_b.verifier import EngineBStateMachineVerifier
from watchtower.normalization.normalizer import TraceNormalizer
from watchtower.persistence.repository import WatchTowerRepository
from watchtower.utils.logging import get_structured_logger

_logger = get_structured_logger("watchtower.audit")


class VerificationEngine(Protocol):
    """Protocol for independent verification engines."""

    def evaluate(self, trace: NormalizedTrace, policy_set: PolicySet) -> CheckerResult: ...


class AuditService:
    """Coordinates differential safety verification and persistence."""

    def __init__(
        self,
        policy_set: PolicySet,
        dataset_version: str = "synthetic-v1.0.0",
        engine_a: VerificationEngine | None = None,
        engine_b: VerificationEngine | None = None,
    ) -> None:
        self.policy_set = policy_set
        self.dataset_version = dataset_version
        self.engine_a: VerificationEngine = engine_a or EngineADeclarativeEvaluator()
        self.engine_b: VerificationEngine = engine_b or EngineBStateMachineVerifier()

    def run_verification_in_memory(
        self,
        call_id: str,
        raw_events: Sequence[dict[str, Any] | ConversationEvent],
        preexisting_issues: list[IngestionIssue] | None = None,
    ) -> AuditResult:
        """Normalize trace and run both engines + comparison without DB I/O."""
        start = perf_counter()
        run_id = f"run-{uuid4()}"
        trace = TraceNormalizer.normalize(
            call_id=call_id,
            raw_events=raw_events,
            preexisting_issues=preexisting_issues,
        )

        res_a = self._safe_run_engine(self.engine_a, "engine_a_declarative", trace)
        res_b = self._safe_run_engine(self.engine_b, "engine_b_state_machine", trace)

        elapsed_ms = (perf_counter() - start) * 1000.0
        audit = DifferentialComparator.compare(
            call_id=call_id,
            run_id=run_id,
            engine_a_result=res_a,
            engine_b_result=res_b,
            policy_set=self.policy_set,
            execution_duration_ms=elapsed_ms,
            dataset_version=self.dataset_version,
        )
        _logger.info(
            "Completed differential audit",
            extra={
                "call_id": call_id,
                "run_id": run_id,
                "severity": audit.overall_severity.value,
                "processing_duration_ms": audit.execution_duration_ms,
                "outcome": audit.final_status.value,
            },
        )
        return audit

    async def run_audit_and_persist(
        self,
        repo: WatchTowerRepository,
        call_id: str,
        preexisting_issues: list[IngestionIssue] | None = None,
    ) -> AuditResult:
        """Load stored events for call_id, run dual engines, and persist transactionally."""
        events = await repo.get_events_for_call(call_id)
        audit = self.run_verification_in_memory(
            call_id=call_id,
            raw_events=list(events),
            preexisting_issues=preexisting_issues,
        )
        await repo.save_policy_set(self.policy_set)
        await repo.save_audit_result(audit)
        return audit

    def _safe_run_engine(
        self,
        engine: VerificationEngine,
        checker_id: str,
        trace: NormalizedTrace,
    ) -> CheckerResult:
        """Execute an engine, converting any unexpected exception into INDETERMINATE."""
        try:
            return engine.evaluate(trace, self.policy_set)
        except Exception as exc:
            indeterminate_findings = [
                Finding(
                    call_id=trace.call_id,
                    policy_id=policy.policy_id,
                    checker_id=checker_id,
                    status=FindingStatus.INDETERMINATE,
                    severity=policy.severity,
                    explanation=f"Engine {checker_id} raised an internal error: {exc}",
                    evidence_event_ids=[],
                    policy_version=policy.version,
                )
                for policy in self.policy_set.policies
                if policy.enabled
            ]
            return CheckerResult(
                checker_id=checker_id,
                call_id=trace.call_id,
                policy_version=self.policy_set.version,
                findings=indeterminate_findings,
                error_message=str(exc),
            )
