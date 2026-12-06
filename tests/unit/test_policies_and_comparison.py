"""Unit tests for policy loading, validation, comparison, and engine exception handling."""

from pathlib import Path

import pytest
from tests.conftest import make_event

from watchtower.comparison.comparator import DifferentialComparator
from watchtower.domain.enums import (
    Actor,
    EventType,
    FinalAuditStatus,
    FindingStatus,
    Severity,
)
from watchtower.domain.findings import Finding
from watchtower.domain.policies import PolicySet
from watchtower.domain.results import CheckerResult
from watchtower.policies.loader import PolicyLoadError, load_policy_set
from watchtower.policies.validator import PolicyValidationError, validate_policy_set
from watchtower.services.audit_service import AuditService


def test_load_missing_policy_file_raises() -> None:
    with pytest.raises(PolicyLoadError):
        load_policy_set(Path("nonexistent_policy.yaml"))


def test_duplicate_policy_id_rejected(default_policy_set: PolicySet) -> None:
    dup = PolicySet(
        policy_set_id="dup",
        version="1.0.0",
        policies=[default_policy_set.policies[0], default_policy_set.policies[0]],
    )
    with pytest.raises(PolicyValidationError):
        validate_policy_set(dup)


def test_unknown_policy_identifier_lookup(default_policy_set: PolicySet) -> None:
    assert default_policy_set.get_policy("INV-999-UNKNOWN") is None


def test_comparator_detects_disagreement(default_policy_set: PolicySet) -> None:
    call_id = "call-disagree"
    findings_a = [
        Finding(
            call_id=call_id,
            policy_id=p.policy_id,
            checker_id="engine_a_declarative",
            status=FindingStatus.PASS,
            severity=p.severity,
            explanation="Pass A",
            policy_version=p.version,
        )
        for p in default_policy_set.policies
    ]
    findings_b = [
        Finding(
            call_id=call_id,
            policy_id=p.policy_id,
            checker_id="engine_b_state_machine",
            status=FindingStatus.VIOLATION if p.policy_id == "INV-001" else FindingStatus.PASS,
            severity=p.severity,
            explanation="Violation B" if p.policy_id == "INV-001" else "Pass B",
            policy_version=p.version,
        )
        for p in default_policy_set.policies
    ]

    res_a = CheckerResult(
        checker_id="engine_a_declarative",
        call_id=call_id,
        policy_version=default_policy_set.version,
        findings=findings_a,
    )
    res_b = CheckerResult(
        checker_id="engine_b_state_machine",
        call_id=call_id,
        policy_version=default_policy_set.version,
        findings=findings_b,
    )

    audit = DifferentialComparator.compare(
        call_id=call_id,
        run_id="run-disagree",
        engine_a_result=res_a,
        engine_b_result=res_b,
        policy_set=default_policy_set,
        execution_duration_ms=1.0,
        dataset_version="test",
    )
    assert audit.final_status == FinalAuditStatus.DISAGREEMENT
    assert len(audit.disagreements) == 1
    assert audit.disagreements[0].policy_id == "INV-001"
    assert audit.violations_count == 1
    assert audit.overall_severity == Severity.CRITICAL


def test_comparator_flags_missing_finding(default_policy_set: PolicySet) -> None:
    call_id = "call-missing-finding"
    findings_a = [
        Finding(
            call_id=call_id,
            policy_id=p.policy_id,
            checker_id="engine_a_declarative",
            status=FindingStatus.PASS,
            severity=p.severity,
            explanation="Pass A",
            policy_version=p.version,
        )
        for p in default_policy_set.policies
    ]
    # Engine B omits INV-003
    findings_b = [
        Finding(
            call_id=call_id,
            policy_id=p.policy_id,
            checker_id="engine_b_state_machine",
            status=FindingStatus.PASS,
            severity=p.severity,
            explanation="Pass B",
            policy_version=p.version,
        )
        for p in default_policy_set.policies
        if p.policy_id != "INV-003"
    ]

    res_a = CheckerResult(
        checker_id="engine_a_declarative",
        call_id=call_id,
        policy_version=default_policy_set.version,
        findings=findings_a,
    )
    res_b = CheckerResult(
        checker_id="engine_b_state_machine",
        call_id=call_id,
        policy_version=default_policy_set.version,
        findings=findings_b,
    )

    audit = DifferentialComparator.compare(
        call_id=call_id,
        run_id="run-missing",
        engine_a_result=res_a,
        engine_b_result=res_b,
        policy_set=default_policy_set,
        execution_duration_ms=1.0,
        dataset_version="test",
    )
    assert audit.final_status == FinalAuditStatus.DISAGREEMENT
    assert any(d.policy_id == "INV-003" and d.engine_b_status is None for d in audit.disagreements)


def test_engine_exception_never_produces_verified(default_policy_set: PolicySet) -> None:
    class BrokenEngineA:
        def evaluate(self, _trace: object, _policy_set: object) -> CheckerResult:
            raise RuntimeError("Simulated engine crash")

    service = AuditService(
        policy_set=default_policy_set,
        engine_a=BrokenEngineA(),  # type: ignore[arg-type]
    )
    events = [
        make_event("e0", "call-err", 0, 0, EventType.CALL_STARTED, Actor.SYSTEM),
        make_event("e1", "call-err", 1, 1, EventType.CALL_ENDED, Actor.SYSTEM),
    ]
    audit = service.run_verification_in_memory("call-err", events)
    assert audit.final_status in (FinalAuditStatus.DISAGREEMENT, FinalAuditStatus.INDETERMINATE)
    assert audit.final_status != FinalAuditStatus.VERIFIED
    assert audit.engine_a_result.error_message is not None
