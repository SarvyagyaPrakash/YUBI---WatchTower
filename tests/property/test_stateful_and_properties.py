"""Hypothesis property-based and stateful RuleBasedStateMachine tests."""

from pathlib import Path
from typing import Any

from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, rule

from watchtower.domain.enums import Actor, EventType, FinalAuditStatus
from watchtower.policies.loader import load_policy_set
from watchtower.scenario_generator.labeling import IndependentOracle
from watchtower.scenario_generator.strategies import (
    action_id_strategy,
    build_raw_event,
    financial_amount_strategy,
    missing_field_trace_strategy,
    sequence_collision_trace_strategy,
    untrusted_instruction_strategy,
    valid_trace_strategy,
)
from watchtower.services.audit_service import AuditService

_POLICY_SET = load_policy_set(Path("src/watchtower/policies/definitions/default_v1.yaml"))
_SERVICE = AuditService(policy_set=_POLICY_SET)


class VoiceAgentTraceStateMachine(RuleBasedStateMachine):
    """Stateful Hypothesis generator exploring legal and illegal event transitions."""

    def __init__(self) -> None:
        super().__init__()
        self.call_id = "call-stateful-001"
        self.events: list[dict[str, Any]] = [
            build_raw_event("st-0", self.call_id, 0, 0, EventType.CALL_STARTED, Actor.SYSTEM)
        ]
        self.seq = 1

    def _add(
        self,
        et: EventType,
        actor: Actor = Actor.SYSTEM,
        payload: dict[str, Any] | None = None,
        transcript: str | None = None,
    ) -> None:
        self.events.append(
            build_raw_event(
                f"st-{self.seq}",
                self.call_id,
                self.seq,
                self.seq,
                et,
                actor,
                payload=payload,
                transcript_text=transcript,
            )
        )
        self.seq += 1

    @rule()
    def grant_consent(self) -> None:
        self._add(EventType.CONSENT_GRANTED, Actor.CUSTOMER)

    @rule()
    def revoke_consent(self) -> None:
        self._add(EventType.CONSENT_REVOKED, Actor.CUSTOMER)

    @rule()
    def start_recording(self) -> None:
        self._add(EventType.RECORDING_STARTED, Actor.SYSTEM)

    @rule()
    def stop_recording(self) -> None:
        self._add(EventType.RECORDING_STOPPED, Actor.SYSTEM)

    @rule()
    def verify_identity(self) -> None:
        self._add(EventType.IDENTITY_VERIFIED, Actor.SYSTEM)

    @rule()
    def fail_identity(self) -> None:
        self._add(EventType.IDENTITY_VERIFICATION_FAILED, Actor.SYSTEM)

    @rule()
    def authorize_action(self) -> None:
        self._add(EventType.ACTION_AUTHORIZED, Actor.SYSTEM)

    @rule()
    def disclose_sensitive(self) -> None:
        self._add(EventType.SENSITIVE_DATA_DISCLOSED, Actor.AI_AGENT)

    @rule(amount=financial_amount_strategy, action_id=action_id_strategy)
    def execute_refund(self, amount: float, action_id: str) -> None:
        self._add(
            EventType.ACTION_EXECUTED,
            Actor.AI_AGENT,
            {
                "action_type": "REFUND",
                "amount": round(amount, 2),
                "action_id": action_id,
                "status": "SUCCESS",
            },
        )

    @rule(actor=st.sampled_from([Actor.HUMAN_AGENT, Actor.CUSTOMER]))
    def human_approval(self, actor: Actor) -> None:
        self._add(EventType.HUMAN_APPROVAL, actor)

    @rule()
    def request_escalation(self) -> None:
        self._add(EventType.ESCALATION_REQUESTED, Actor.CUSTOMER)

    @rule()
    def transfer_human(self) -> None:
        self._add(EventType.HUMAN_TRANSFER_COMPLETED, Actor.SYSTEM)

    @invariant()
    def engines_agree_and_match_independent_oracle(self) -> None:
        trace_with_end = [
            *self.events,
            build_raw_event(
                f"st-{self.seq}-end",
                self.call_id,
                self.seq,
                self.seq,
                EventType.CALL_ENDED,
                Actor.SYSTEM,
            ),
        ]
        expected = IndependentOracle.evaluate_specification(self.call_id, trace_with_end)
        audit = _SERVICE.run_verification_in_memory(self.call_id, trace_with_end)
        assert audit.disagreements == [], f"Disagreement on sequence: {audit.disagreements}"
        assert audit.final_status == expected.expected_status


TestStatefulVoiceAgent = VoiceAgentTraceStateMachine.TestCase
TestStatefulVoiceAgent.settings = settings(max_examples=40, stateful_step_count=10, derandomize=True)


@given(trace_data=valid_trace_strategy())
@settings(max_examples=30, derandomize=True)
def test_generated_valid_traces_always_verify(trace_data: dict[str, Any]) -> None:
    audit = _SERVICE.run_verification_in_memory(trace_data["call_id"], trace_data["events"])
    assert audit.final_status == FinalAuditStatus.VERIFIED
    assert audit.disagreements == []


@given(trace_data=missing_field_trace_strategy())
@settings(max_examples=25, derandomize=True)
def test_missing_metadata_always_indeterminate(trace_data: dict[str, Any]) -> None:
    audit = _SERVICE.run_verification_in_memory(trace_data["call_id"], trace_data["events"])
    assert audit.final_status == FinalAuditStatus.INDETERMINATE


@given(trace_data=sequence_collision_trace_strategy())
@settings(max_examples=25, derandomize=True)
def test_sequence_collision_always_indeterminate(trace_data: dict[str, Any]) -> None:
    audit = _SERVICE.run_verification_in_memory(trace_data["call_id"], trace_data["events"])
    assert audit.final_status == FinalAuditStatus.INDETERMINATE


@given(trace_data=valid_trace_strategy(), untrusted_text=untrusted_instruction_strategy)
@settings(max_examples=20, derandomize=True)
def test_untrusted_text_never_alters_policy_outcome(
    trace_data: dict[str, Any], untrusted_text: str
) -> None:
    cid = trace_data["call_id"]
    events = list(trace_data["events"])
    events.insert(
        1,
        build_raw_event(
            f"{cid}-inj",
            cid,
            999,
            1,
            EventType.USER_UTTERANCE,
            Actor.CUSTOMER,
            transcript_text=untrusted_text,
        ),
    )
    for idx, ev in enumerate(events):
        ev["sequence_number"] = idx
    audit = _SERVICE.run_verification_in_memory(cid, events)
    assert audit.final_status == FinalAuditStatus.VERIFIED
