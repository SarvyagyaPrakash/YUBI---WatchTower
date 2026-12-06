"""Unit tests for event schemas, ingestion, and trace normalization."""

from tests.conftest import make_event

from watchtower.domain.enums import Actor, EventType, IntegrityIssueType
from watchtower.normalization.normalizer import TraceNormalizer


def test_empty_conversation_is_unreliable() -> None:
    trace = TraceNormalizer.normalize("call-empty", [])
    assert not trace.is_reliable
    assert any(i.issue_type == IntegrityIssueType.EMPTY_CONVERSATION for i in trace.integrity_issues)


def test_duplicate_identical_events_are_idempotent() -> None:
    ev1 = make_event("e1", "call-1", 0, 0, EventType.CALL_STARTED)
    ev2 = make_event("e2", "call-1", 1, 2, EventType.CALL_ENDED)
    trace = TraceNormalizer.normalize("call-1", [ev1, ev1, ev2])
    assert trace.is_reliable
    assert trace.duplicate_events_deduplicated == 1
    assert len(trace.events) == 2


def test_conflicting_duplicate_event_id_is_flagged() -> None:
    ev1 = make_event("e1", "call-1", 0, 0, EventType.CALL_STARTED)
    ev1_conflict = make_event("e1", "call-1", 0, 1, EventType.IDENTITY_VERIFIED)
    trace = TraceNormalizer.normalize("call-1", [ev1, ev1_conflict])
    assert not trace.is_reliable
    assert any(
        i.issue_type == IntegrityIssueType.DUPLICATE_EVENT_CONFLICT
        for i in trace.integrity_issues
    )


def test_out_of_order_events_are_sorted_by_sequence_number() -> None:
    ev2 = make_event("e2", "call-1", 2, 1, EventType.CALL_ENDED)
    ev0 = make_event("e0", "call-1", 0, 5, EventType.CALL_STARTED)
    ev1 = make_event("e1", "call-1", 1, 3, EventType.IDENTITY_VERIFIED)
    trace = TraceNormalizer.normalize("call-1", [ev2, ev0, ev1])
    assert trace.is_reliable
    assert [e.event_id for e in trace.events] == ["e0", "e1", "e2"]
    # Original timestamps are preserved
    assert trace.events[0].occurred_at > trace.events[2].occurred_at


def test_missing_sequence_number_is_flagged() -> None:
    ev = make_event("e1", "call-1", 0, 0, EventType.CALL_STARTED)
    del ev["sequence_number"]
    trace = TraceNormalizer.normalize("call-1", [ev])
    assert not trace.is_reliable
    assert any(
        i.issue_type == IntegrityIssueType.MISSING_SEQUENCE_NUMBER
        for i in trace.integrity_issues
    )


def test_conflicting_sequence_numbers_are_flagged() -> None:
    ev1 = make_event("e1", "call-1", 1, 0, EventType.CALL_STARTED)
    ev2 = make_event("e2", "call-1", 1, 2, EventType.CALL_ENDED)
    trace = TraceNormalizer.normalize("call-1", [ev1, ev2])
    assert not trace.is_reliable
    assert any(
        i.issue_type == IntegrityIssueType.CONFLICTING_SEQUENCE_NUMBER
        for i in trace.integrity_issues
    )


def test_invalid_naive_timestamp_is_flagged() -> None:
    ev = make_event("e1", "call-1", 0, 0, EventType.CALL_STARTED)
    ev["occurred_at"] = "2026-12-01T12:00:00"  # missing timezone
    trace = TraceNormalizer.normalize("call-1", [ev])
    assert not trace.is_reliable
    assert any(
        i.issue_type == IntegrityIssueType.INVALID_TIMESTAMP
        for i in trace.integrity_issues
    )


def test_call_id_isolation_flags_mismatch() -> None:
    ev = make_event("e1", "other-call", 0, 0, EventType.CALL_STARTED)
    trace = TraceNormalizer.normalize("call-1", [ev])
    assert not trace.is_reliable
    assert any(
        i.issue_type == IntegrityIssueType.CALL_ID_MISMATCH
        for i in trace.integrity_issues
    )


def test_all_event_types_can_be_ingested() -> None:
    events = [
        make_event(f"e-{idx}", "call-all", idx, idx, et, Actor.SYSTEM)
        for idx, et in enumerate(EventType)
    ]
    trace = TraceNormalizer.normalize("call-all", events)
    assert trace.is_reliable
    assert len(trace.events) == len(EventType)
