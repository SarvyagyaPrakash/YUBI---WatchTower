"""Property-based tests using Hypothesis."""

from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from tests.conftest import make_event

from watchtower.domain.enums import Actor, EventType
from watchtower.normalization.normalizer import TraceNormalizer
from watchtower.policies.loader import load_policy_set
from watchtower.services.audit_service import AuditService

_POLICY_SET = load_policy_set(Path("src/watchtower/policies/definitions/default_v1.yaml"))


@given(st.permutations([0, 1, 2, 3, 4]))
@settings(max_examples=30)
def test_arrival_order_invariance(perm: list[int]) -> None:
    """Shuffling event arrival order must yield identical normalized traces and audit outcomes."""
    call_id = "call-hyp-perm"
    ordered_events = [
        make_event("e0", call_id, 0, 0, EventType.CALL_STARTED, Actor.SYSTEM),
        make_event("e1", call_id, 1, 1, EventType.IDENTITY_VERIFIED, Actor.SYSTEM),
        make_event("e2", call_id, 2, 2, EventType.ACTION_AUTHORIZED, Actor.SYSTEM),
        make_event("e3", call_id, 3, 3, EventType.SENSITIVE_DATA_DISCLOSED, Actor.AI_AGENT),
        make_event("e4", call_id, 4, 4, EventType.CALL_ENDED, Actor.SYSTEM),
    ]
    shuffled = [ordered_events[i] for i in perm]

    service = AuditService(policy_set=_POLICY_SET)
    audit_ordered = service.run_verification_in_memory(call_id, ordered_events)
    audit_shuffled = service.run_verification_in_memory(call_id, shuffled)

    assert audit_ordered.final_status == audit_shuffled.final_status
    assert [f.status for f in audit_ordered.engine_a_result.findings] == [
        f.status for f in audit_shuffled.engine_a_result.findings
    ]
    assert [f.status for f in audit_ordered.engine_b_result.findings] == [
        f.status for f in audit_shuffled.engine_b_result.findings
    ]


@given(st.integers(min_value=1, max_value=5))
@settings(max_examples=10)
def test_duplicate_idempotency_property(repeat_count: int) -> None:
    """Repeating identical events N times must always deduplicate cleanly."""
    call_id = "call-hyp-dup"
    ev0 = make_event("e0", call_id, 0, 0, EventType.CALL_STARTED, Actor.SYSTEM)
    ev1 = make_event("e1", call_id, 1, 1, EventType.CALL_ENDED, Actor.SYSTEM)
    raw = [ev0] * repeat_count + [ev1]

    trace = TraceNormalizer.normalize(call_id, raw)
    assert trace.is_reliable
    assert len(trace.events) == 2
    assert trace.duplicate_events_deduplicated == repeat_count - 1
