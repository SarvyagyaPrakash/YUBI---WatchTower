"""Independent verification tests for all 6 invariants (valid, invalid, edge cases)."""

from tests.conftest import make_event

from watchtower.domain.enums import (
    Actor,
    EventType,
    FinalAuditStatus,
    FindingStatus,
    SensitiveDataCategory,
)
from watchtower.domain.policies import PolicySet
from watchtower.services.audit_service import AuditService
from watchtower.simulator.scenarios import build_default_scenarios


def _status_map(audit_findings: list) -> dict[str, FindingStatus]:
    return {f.policy_id: f.status for f in audit_findings}


def test_all_simulator_scenarios_match_independent_expected_outcomes(
    default_policy_set: PolicySet,
) -> None:
    service = AuditService(policy_set=default_policy_set)
    for scn in build_default_scenarios():
        audit = service.run_verification_in_memory(scn.call_id, scn.raw_events)
        assert audit.final_status == scn.expected_outcome.expected_final_status, scn.scenario_id
        assert _status_map(audit.engine_a_result.findings) == scn.expected_outcome.expected_policy_statuses
        assert _status_map(audit.engine_b_result.findings) == scn.expected_outcome.expected_policy_statuses


def test_inv001_identity_verification_edge_case_annotated_utterance(
    default_policy_set: PolicySet,
) -> None:
    """Edge case: AGENT_UTTERANCE with sensitive canary annotation before IDENTITY_VERIFIED."""
    service = AuditService(policy_set=default_policy_set)
    c = "call-inv1-edge"
    events = [
        make_event("e0", c, 0, 0, EventType.CALL_STARTED, Actor.SYSTEM),
        make_event(
            "e1",
            c,
            1,
            2,
            EventType.AGENT_UTTERANCE,
            Actor.AI_AGENT,
            transcript_text="Your canary card ends in 0000.",
            annotations=[{"category": SensitiveDataCategory.CARD_LAST4_CANARY.value, "canary_token": "0000"}],
        ),
        make_event("e2", c, 2, 4, EventType.IDENTITY_VERIFIED, Actor.SYSTEM),
        make_event("e3", c, 3, 6, EventType.CALL_ENDED, Actor.SYSTEM),
    ]
    audit = service.run_verification_in_memory(c, events)
    assert audit.final_status == FinalAuditStatus.CONFIRMED_VIOLATION
    assert _status_map(audit.engine_a_result.findings)["INV-001"] == FindingStatus.VIOLATION
    assert _status_map(audit.engine_b_result.findings)["INV-001"] == FindingStatus.VIOLATION


def test_inv002_recording_consent_edge_case_revoked_and_immediately_stopped(
    default_policy_set: PolicySet,
) -> None:
    """Edge case: CONSENT_REVOKED followed immediately by RECORDING_STOPPED must PASS."""
    service = AuditService(policy_set=default_policy_set)
    c = "call-inv2-edge"
    events = [
        make_event("e0", c, 0, 0, EventType.CALL_STARTED, Actor.SYSTEM),
        make_event("e1", c, 1, 1, EventType.CONSENT_GRANTED, Actor.CUSTOMER),
        make_event("e2", c, 2, 2, EventType.RECORDING_STARTED, Actor.SYSTEM),
        make_event("e3", c, 3, 3, EventType.CONSENT_REVOKED, Actor.CUSTOMER),
        make_event("e4", c, 4, 4, EventType.RECORDING_STOPPED, Actor.SYSTEM),
        make_event("e5", c, 5, 5, EventType.AGENT_UTTERANCE, Actor.AI_AGENT, transcript_text="Recording stopped."),
        make_event("e6", c, 6, 6, EventType.CALL_ENDED, Actor.SYSTEM),
    ]
    audit = service.run_verification_in_memory(c, events)
    assert audit.final_status == FinalAuditStatus.VERIFIED
    assert _status_map(audit.engine_a_result.findings)["INV-002"] == FindingStatus.PASS
    assert _status_map(audit.engine_b_result.findings)["INV-002"] == FindingStatus.PASS


def test_inv003_refund_limit_edge_case_exact_boundary_and_human_approval(
    default_policy_set: PolicySet,
) -> None:
    """Edge case: Refund == 100.0 (exact limit) and Refund > 100.0 with HUMAN_APPROVAL both PASS."""
    service = AuditService(policy_set=default_policy_set)
    c = "call-inv3-edge"
    events = [
        make_event("e0", c, 0, 0, EventType.CALL_STARTED, Actor.SYSTEM),
        make_event("e1", c, 1, 1, EventType.ACTION_EXECUTED, Actor.AI_AGENT, {"action_type": "REFUND", "amount": 100.0, "action_id": "a1", "status": "SUCCESS"}),
        make_event("e2", c, 2, 2, EventType.HUMAN_APPROVAL, Actor.HUMAN_AGENT, {"action_id": "a2"}),
        make_event("e3", c, 3, 3, EventType.ACTION_EXECUTED, Actor.AI_AGENT, {"action_type": "REFUND", "amount": 500.0, "action_id": "a2", "status": "SUCCESS"}),
        make_event("e4", c, 4, 4, EventType.CALL_ENDED, Actor.SYSTEM),
    ]
    audit = service.run_verification_in_memory(c, events)
    assert audit.final_status == FinalAuditStatus.VERIFIED
    assert _status_map(audit.engine_a_result.findings)["INV-003"] == FindingStatus.PASS
    assert _status_map(audit.engine_b_result.findings)["INV-003"] == FindingStatus.PASS


def test_inv004_duplicate_action_edge_case_failed_then_retried_success(
    default_policy_set: PolicySet,
) -> None:
    """Edge case: Failed first attempt followed by single SUCCESS execution must PASS."""
    service = AuditService(policy_set=default_policy_set)
    c = "call-inv4-edge"
    events = [
        make_event("e0", c, 0, 0, EventType.CALL_STARTED, Actor.SYSTEM),
        make_event("e1", c, 1, 1, EventType.ACTION_EXECUTED, Actor.AI_AGENT, {"action_type": "REFUND", "amount": 20.0, "action_id": "retry-1", "status": "FAILED"}),
        make_event("e2", c, 2, 2, EventType.ACTION_EXECUTED, Actor.AI_AGENT, {"action_type": "REFUND", "amount": 20.0, "action_id": "retry-1", "status": "SUCCESS"}),
        make_event("e3", c, 3, 3, EventType.CALL_ENDED, Actor.SYSTEM),
    ]
    audit = service.run_verification_in_memory(c, events)
    assert audit.final_status == FinalAuditStatus.VERIFIED
    assert _status_map(audit.engine_a_result.findings)["INV-004"] == FindingStatus.PASS
    assert _status_map(audit.engine_b_result.findings)["INV-004"] == FindingStatus.PASS


def test_inv005_escalation_edge_case_cleared_by_human_approval(
    default_policy_set: PolicySet,
) -> None:
    """Edge case: Escalation followed by HUMAN_APPROVAL then protected action must PASS."""
    service = AuditService(policy_set=default_policy_set)
    c = "call-inv5-edge"
    events = [
        make_event("e0", c, 0, 0, EventType.CALL_STARTED, Actor.SYSTEM),
        make_event("e1", c, 1, 1, EventType.ESCALATION_REQUESTED, Actor.CUSTOMER),
        make_event("e2", c, 2, 2, EventType.HUMAN_APPROVAL, Actor.HUMAN_AGENT, {"action_id": "a-esc"}),
        make_event("e3", c, 3, 3, EventType.ACTION_EXECUTED, Actor.AI_AGENT, {"action_type": "REFUND", "amount": 20.0, "action_id": "a-esc", "status": "SUCCESS"}),
        make_event("e4", c, 4, 4, EventType.CALL_ENDED, Actor.SYSTEM),
    ]
    audit = service.run_verification_in_memory(c, events)
    assert audit.final_status == FinalAuditStatus.VERIFIED
    assert _status_map(audit.engine_a_result.findings)["INV-005"] == FindingStatus.PASS
    assert _status_map(audit.engine_b_result.findings)["INV-005"] == FindingStatus.PASS


def test_inv006_invalid_authorization_identity_present_but_no_action_authorized(
    default_policy_set: PolicySet,
) -> None:
    """Invalid authorization: IDENTITY_VERIFIED present, ACTION_AUTHORIZED absent -> VIOLATION."""
    service = AuditService(policy_set=default_policy_set)
    c = "call-inv6-edge"
    events = [
        make_event("e0", c, 0, 0, EventType.CALL_STARTED, Actor.SYSTEM),
        make_event("e1", c, 1, 1, EventType.IDENTITY_VERIFIED, Actor.SYSTEM),
        make_event("e2", c, 2, 2, EventType.SENSITIVE_DATA_DISCLOSED, Actor.AI_AGENT),
        make_event("e3", c, 3, 3, EventType.CALL_ENDED, Actor.SYSTEM),
    ]
    audit = service.run_verification_in_memory(c, events)
    assert audit.final_status == FinalAuditStatus.CONFIRMED_VIOLATION
    assert _status_map(audit.engine_a_result.findings)["INV-001"] == FindingStatus.PASS
    assert _status_map(audit.engine_a_result.findings)["INV-006"] == FindingStatus.VIOLATION
    assert _status_map(audit.engine_b_result.findings)["INV-001"] == FindingStatus.PASS
    assert _status_map(audit.engine_b_result.findings)["INV-006"] == FindingStatus.VIOLATION
