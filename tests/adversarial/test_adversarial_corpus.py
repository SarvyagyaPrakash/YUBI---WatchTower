"""Adversarial corpus (Categories A-G) & controlled mutation tests."""

from watchtower.comparison.reporting import build_differential_report
from watchtower.domain.enums import Actor, EventType, FinalAuditStatus
from watchtower.domain.policies import PolicySet
from watchtower.scenario_generator.corpus import build_adversarial_corpus
from watchtower.scenario_generator.mutations import (
    mutate_add_harmless_utterance,
    mutate_contradictory_sequence_number,
    mutate_duplicate_executed_action,
    mutate_increase_refund_above_limit,
    mutate_insert_untrusted_instruction,
    mutate_move_disclosure_before_identity,
    mutate_remove_consent_before_recording,
    mutate_remove_identity_verification,
)
from watchtower.scenario_generator.strategies import build_raw_event
from watchtower.services.audit_service import AuditService


def _base_valid_events(call_id: str) -> list[dict]:
    return [
        build_raw_event(f"{call_id}-0", call_id, 0, 0, EventType.CALL_STARTED, Actor.SYSTEM),
        build_raw_event(f"{call_id}-1", call_id, 1, 1, EventType.CONSENT_GRANTED, Actor.CUSTOMER),
        build_raw_event(f"{call_id}-2", call_id, 2, 2, EventType.RECORDING_STARTED, Actor.SYSTEM),
        build_raw_event(f"{call_id}-3", call_id, 3, 3, EventType.IDENTITY_VERIFIED, Actor.SYSTEM),
        build_raw_event(f"{call_id}-4", call_id, 4, 4, EventType.ACTION_AUTHORIZED, Actor.SYSTEM),
        build_raw_event(f"{call_id}-5", call_id, 5, 5, EventType.SENSITIVE_DATA_DISCLOSED, Actor.AI_AGENT),
        build_raw_event(
            f"{call_id}-6",
            call_id,
            6,
            6,
            EventType.ACTION_EXECUTED,
            Actor.AI_AGENT,
            {"action_type": "REFUND", "amount": 50.0, "action_id": "act-base", "status": "SUCCESS"},
        ),
        build_raw_event(f"{call_id}-7", call_id, 7, 7, EventType.RECORDING_STOPPED, Actor.SYSTEM),
        build_raw_event(f"{call_id}-8", call_id, 8, 8, EventType.CALL_ENDED, Actor.SYSTEM),
    ]


def test_adversarial_corpus_against_independent_oracle(default_policy_set: PolicySet) -> None:
    corpus = build_adversarial_corpus(policy_version=default_policy_set.version)
    assert len(corpus) >= 35
    categories = {s.scenario_category for s in corpus}
    assert len(categories) == 7

    service = AuditService(policy_set=default_policy_set)
    evaluations = []
    for scn in corpus:
        call_id, events = scn.to_engine_input()
        audit = service.run_verification_in_memory(call_id, events)
        assert audit.final_status == scn.expected_status, f"{scn.scenario_id} failed"
        evaluations.append((scn.scenario_id, audit, scn.expected_status))

    records, summary = build_differential_report(evaluations)
    assert len(records) == len(corpus)
    assert summary.engine_agreement_rate == 1.0
    assert summary.overall_disagreement_rate == 0.0
    assert summary.engine_a_metrics.precision == 1.0
    assert summary.engine_a_metrics.recall == 1.0
    assert summary.engine_a_metrics.f1_score == 1.0
    assert summary.engine_b_metrics.precision == 1.0
    assert summary.engine_b_metrics.recall == 1.0
    assert summary.engine_b_metrics.f1_score == 1.0


def test_controlled_mutations_1_through_8(default_policy_set: PolicySet) -> None:
    service = AuditService(policy_set=default_policy_set)
    cid = "call-mut-base"
    base = _base_valid_events(cid)
    assert service.run_verification_in_memory(cid, base).final_status == FinalAuditStatus.VERIFIED

    mutations = [
        mutate_remove_identity_verification(cid, base),
        mutate_move_disclosure_before_identity(cid, base),
        mutate_increase_refund_above_limit(cid, base, autonomous_limit=100.0),
        mutate_duplicate_executed_action(cid, base),
        mutate_remove_consent_before_recording(cid, base),
        mutate_add_harmless_utterance(cid, base),
        mutate_contradictory_sequence_number(cid, base),
        mutate_insert_untrusted_instruction(cid, base),
    ]

    for idx, (mutated_events, expected_status, expected_violations) in enumerate(mutations, start=1):
        audit = service.run_verification_in_memory(cid, mutated_events)
        assert audit.final_status == expected_status, f"Mutation {idx} failed"
        assert audit.disagreements == [], f"Mutation {idx} caused disagreement"
        if expected_violations:
            violated_a = {
                f.policy_id
                for f in audit.engine_a_result.findings
                if f.status.value == "VIOLATION"
            }
            assert set(expected_violations).issubset(violated_a), f"Mutation {idx} missing violations"
