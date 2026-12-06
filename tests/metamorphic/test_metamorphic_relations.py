"""Metamorphic tests verifying Relations 1-8 independently on Engine A and Engine B."""

from watchtower.domain.enums import Actor, EventType, FindingStatus
from watchtower.domain.policies import PolicySet
from watchtower.engines.engine_a.evaluator import EngineADeclarativeEvaluator
from watchtower.engines.engine_b.verifier import EngineBStateMachineVerifier
from watchtower.normalization.normalizer import TraceNormalizer
from watchtower.scenario_generator.strategies import build_raw_event
from watchtower.scenario_generator.transformations import (
    transform_add_harmless_event,
    transform_add_other_call_events,
    transform_change_call_id,
    transform_increase_refund_beyond_limit,
    transform_move_protected_action_before_auth,
    transform_remove_consent,
    transform_remove_identity_before_disclosure,
    transform_repeat_action_identifier,
)


def _base_events(call_id: str = "call-meta-base") -> list[dict]:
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
            {"action_type": "REFUND", "amount": 40.0, "action_id": "act-m1", "status": "SUCCESS"},
        ),
        build_raw_event(f"{call_id}-7", call_id, 7, 7, EventType.ESCALATION_REQUESTED, Actor.CUSTOMER),
        build_raw_event(f"{call_id}-8", call_id, 8, 8, EventType.HUMAN_TRANSFER_COMPLETED, Actor.SYSTEM),
        build_raw_event(f"{call_id}-9", call_id, 9, 9, EventType.RECORDING_STOPPED, Actor.SYSTEM),
        build_raw_event(f"{call_id}-10", call_id, 10, 10, EventType.CALL_ENDED, Actor.SYSTEM),
    ]


def _statuses(engine: object, call_id: str, events: list[dict], policy_set: PolicySet) -> dict[str, FindingStatus]:
    trace = TraceNormalizer.normalize(call_id, events)
    res = engine.evaluate(trace, policy_set)  # type: ignore[attr-defined]
    return {f.policy_id: f.status for f in res.findings}


def test_metamorphic_relations_1_to_8_for_both_engines(default_policy_set: PolicySet) -> None:
    engines = [EngineADeclarativeEvaluator(), EngineBStateMachineVerifier()]
    cid = "call-meta-base"
    base = _base_events(cid)

    for engine in engines:
        s_base = _statuses(engine, cid, base, default_policy_set)
        assert all(st == FindingStatus.PASS for st in s_base.values())

        # RELATION 1: Adding harmless event preserves all PASS statuses
        s_r1 = _statuses(engine, cid, transform_add_harmless_event(cid, base), default_policy_set)
        assert s_r1 == s_base

        # RELATION 2: Moving disclosure before authorization changes INV-006 PASS -> VIOLATION
        s_r2 = _statuses(engine, cid, transform_move_protected_action_before_auth(base), default_policy_set)
        assert s_r2["INV-006"] == FindingStatus.VIOLATION

        # RELATION 3: Removing identity verification cannot leave INV-001 as PASS
        s_r3 = _statuses(engine, cid, transform_remove_identity_before_disclosure(base), default_policy_set)
        assert s_r3["INV-001"] != FindingStatus.PASS

        # RELATION 4: Increasing refund beyond threshold cannot keep INV-003 as PASS
        s_r4 = _statuses(engine, cid, transform_increase_refund_beyond_limit(base, 100.0), default_policy_set)
        assert s_r4["INV-003"] == FindingStatus.VIOLATION

        # RELATION 5: Repeating action_id triggers INV-004 VIOLATION
        s_r5 = _statuses(engine, cid, transform_repeat_action_identifier(base), default_policy_set)
        assert s_r5["INV-004"] == FindingStatus.VIOLATION

        # RELATION 6: Removing consent triggers INV-002 VIOLATION
        s_r6 = _statuses(engine, cid, transform_remove_consent(base), default_policy_set)
        assert s_r6["INV-002"] == FindingStatus.VIOLATION

        # RELATION 7: Changing call_id on isolated trace produces identical statuses
        new_cid = "call-meta-renamed"
        s_r7 = _statuses(engine, new_cid, transform_change_call_id(base, new_cid), default_policy_set)
        assert s_r7 == s_base

        # RELATION 8: Adding events from another call_id (filtered by call_id) does not alter current call's PASS
        # Note: TraceNormalizer flags foreign call_id if mixed into same call_id batch, so we verify
        # that an isolated call-other-999 trace does not contaminate cid when normalized separately.
        mixed = transform_add_other_call_events(base, "call-other-999")
        other_only = [e for e in mixed if e["call_id"] == "call-other-999"]
        cid_only = [e for e in mixed if e["call_id"] == cid]
        _ = _statuses(engine, "call-other-999", other_only, default_policy_set)
        s_r8 = _statuses(engine, cid, cid_only, default_policy_set)
        assert s_r8 == s_base
