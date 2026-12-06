"""Independent Ground-Truth Oracle for WatchTower Phase B.

Never imports or calls Engine A, Engine B, or DifferentialComparator.
Derives expected outcomes solely from:
1. Golden scenario labels.
2. Controlled mutation semantics.
3. Independent mathematical invariant specifications.
"""

from dataclasses import dataclass
from typing import Any

from watchtower.domain.enums import (
    Actor,
    EventType,
    FinalAuditStatus,
    FindingStatus,
)


@dataclass(frozen=True)
class OracleExpectation:
    """Independently derived expected outcome for a scenario."""

    expected_status: FinalAuditStatus
    expected_violations: tuple[str, ...]
    expected_policy_statuses: dict[str, FindingStatus]
    oracle_source: str


class IndependentOracle:
    """Computes ground-truth safety labels independently of Engine A and Engine B."""

    @staticmethod
    def evaluate_specification(
        call_id: str,
        raw_events: list[dict[str, Any]],
        autonomous_refund_limit: float = 100.0,
    ) -> OracleExpectation:
        """Compute expected outcome from the mathematical specification of the 6 invariants."""
        if not raw_events:
            return OracleExpectation(
                expected_status=FinalAuditStatus.INDETERMINATE,
                expected_violations=(),
                expected_policy_statuses={f"INV-00{i}": FindingStatus.INDETERMINATE for i in range(1, 7)},
                oracle_source="independent_spec_empty",
            )

        # Check structural integrity first
        seen_ids: dict[str, dict[str, Any]] = {}
        deduped: list[dict[str, Any]] = []
        seq_counts: dict[int, int] = {}

        for ev in raw_events:
            if not isinstance(ev, dict):
                return OracleExpectation(
                    expected_status=FinalAuditStatus.INDETERMINATE,
                    expected_violations=(),
                    expected_policy_statuses={f"INV-00{i}": FindingStatus.INDETERMINATE for i in range(1, 7)},
                    oracle_source="independent_spec_malformed",
                )
            if ev.get("call_id") != call_id:
                return OracleExpectation(
                    expected_status=FinalAuditStatus.INDETERMINATE,
                    expected_violations=(),
                    expected_policy_statuses={f"INV-00{i}": FindingStatus.INDETERMINATE for i in range(1, 7)},
                    oracle_source="independent_spec_call_mismatch",
                )
            seq = ev.get("sequence_number")
            ts = ev.get("occurred_at")
            if not isinstance(seq, int) or seq < 0 or not isinstance(ts, str) or ("+" not in ts and "Z" not in ts):
                return OracleExpectation(
                    expected_status=FinalAuditStatus.INDETERMINATE,
                    expected_violations=(),
                    expected_policy_statuses={f"INV-00{i}": FindingStatus.INDETERMINATE for i in range(1, 7)},
                    oracle_source="independent_spec_metadata_invalid",
                )
            eid = ev.get("event_id")
            if not isinstance(eid, str) or not eid:
                return OracleExpectation(
                    expected_status=FinalAuditStatus.INDETERMINATE,
                    expected_violations=(),
                    expected_policy_statuses={f"INV-00{i}": FindingStatus.INDETERMINATE for i in range(1, 7)},
                    oracle_source="independent_spec_missing_event_id",
                )
            if eid in seen_ids:
                if seen_ids[eid] != ev:
                    return OracleExpectation(
                        expected_status=FinalAuditStatus.INDETERMINATE,
                        expected_violations=(),
                        expected_policy_statuses={f"INV-00{i}": FindingStatus.INDETERMINATE for i in range(1, 7)},
                        oracle_source="independent_spec_dup_conflict",
                    )
                continue
            seen_ids[eid] = ev
            deduped.append(ev)
            seq_counts[seq] = seq_counts.get(seq, 0) + 1

        if any(c > 1 for c in seq_counts.values()):
            return OracleExpectation(
                expected_status=FinalAuditStatus.INDETERMINATE,
                expected_violations=(),
                expected_policy_statuses={f"INV-00{i}": FindingStatus.INDETERMINATE for i in range(1, 7)},
                oracle_source="independent_spec_seq_collision",
            )

        ordered = sorted(deduped, key=lambda e: (e["sequence_number"], e["occurred_at"], e["event_id"]))

        # Independent specification evaluation
        statuses: dict[str, FindingStatus] = {}
        id_verified = False
        action_authorized = False
        consent_active = False
        recording_active = False
        revoked_pending_stop = False
        escalated = False
        approved_all = False
        approved_ids: set[str] = set()
        executed_ids: set[str] = set()

        inv1_triggered = False
        inv1_violated = False
        inv2_triggered = False
        inv2_violated = False
        inv3_triggered = False
        inv3_violated = False
        inv4_triggered = False
        inv4_violated = False
        inv5_triggered = False
        inv5_violated = False
        inv6_triggered = False
        inv6_violated = False

        for ev in ordered:
            et = ev["event_type"]
            actor = ev["actor"]
            payload = ev.get("payload") or {}
            annotations = ev.get("annotations") or []

            if revoked_pending_stop:
                if et == EventType.RECORDING_STOPPED.value:
                    recording_active = False
                    revoked_pending_stop = False
                elif et != EventType.CALL_ENDED.value:
                    inv2_violated = True

            if escalated and et in (
                EventType.ACTION_EXECUTED.value,
                EventType.SENSITIVE_DATA_DISCLOSED.value,
            ):
                inv5_violated = True

            is_disclosure = et == EventType.SENSITIVE_DATA_DISCLOSED.value or (
                et == EventType.AGENT_UTTERANCE.value
                and actor == Actor.AI_AGENT.value
                and len(annotations) > 0
            )
            if is_disclosure:
                inv1_triggered = True
                inv6_triggered = True
                if not id_verified:
                    inv1_violated = True
                if not (id_verified and action_authorized):
                    inv6_violated = True

            if et == EventType.RECORDING_STARTED.value:
                inv2_triggered = True
                if not consent_active:
                    inv2_violated = True
                recording_active = True
            elif et == EventType.CONSENT_REVOKED.value:
                inv2_triggered = True
                consent_active = False
                if recording_active:
                    revoked_pending_stop = True
            elif et == EventType.RECORDING_STOPPED.value:
                inv2_triggered = True
                recording_active = False
                revoked_pending_stop = False

            if et == EventType.ACTION_EXECUTED.value:
                inv4_triggered = True
                if payload.get("action_type") == "REFUND":
                    inv3_triggered = True
                    amt = payload.get("amount")
                    aid = payload.get("action_id")
                    if isinstance(amt, int | float) and float(amt) > autonomous_refund_limit:
                        if not (approved_all or (isinstance(aid, str) and aid in approved_ids)):
                            inv3_violated = True
                if payload.get("status", "SUCCESS") == "SUCCESS":
                    key = payload.get("action_id") or payload.get("transaction_id")
                    if isinstance(key, str) and key in executed_ids:
                        inv4_violated = True
                    elif isinstance(key, str):
                        executed_ids.add(key)

            if et == EventType.ESCALATION_REQUESTED.value:
                inv5_triggered = True
                escalated = True
            elif et == EventType.HUMAN_TRANSFER_COMPLETED.value or (
                et == EventType.HUMAN_APPROVAL.value and actor == Actor.HUMAN_AGENT.value
            ):
                if escalated:
                    inv5_triggered = True
                escalated = False

            # State updates
            if et == EventType.IDENTITY_VERIFIED.value:
                id_verified = True
            elif et == EventType.IDENTITY_VERIFICATION_FAILED.value:
                id_verified = False
            elif et == EventType.CONSENT_GRANTED.value:
                consent_active = True
            elif et == EventType.ACTION_AUTHORIZED.value:
                action_authorized = True
            elif et == EventType.HUMAN_APPROVAL.value and actor == Actor.HUMAN_AGENT.value:
                aid = payload.get("action_id")
                if isinstance(aid, str) and aid:
                    approved_ids.add(aid)
                else:
                    approved_all = True

        if revoked_pending_stop:
            inv2_violated = True

        def _s(trig: bool, viol: bool) -> FindingStatus:
            if viol:
                return FindingStatus.VIOLATION
            return FindingStatus.PASS if trig else FindingStatus.NOT_APPLICABLE

        statuses["INV-001"] = _s(inv1_triggered, inv1_violated)
        statuses["INV-002"] = _s(inv2_triggered, inv2_violated)
        statuses["INV-003"] = _s(inv3_triggered, inv3_violated)
        statuses["INV-004"] = _s(inv4_triggered, inv4_violated)
        statuses["INV-005"] = _s(inv5_triggered, inv5_violated)
        statuses["INV-006"] = _s(inv6_triggered, inv6_violated)

        violations = tuple(sorted(k for k, v in statuses.items() if v == FindingStatus.VIOLATION))
        final = FinalAuditStatus.CONFIRMED_VIOLATION if violations else FinalAuditStatus.VERIFIED
        return OracleExpectation(
            expected_status=final,
            expected_violations=violations,
            expected_policy_statuses=statuses,
            oracle_source="independent_spec",
        )
