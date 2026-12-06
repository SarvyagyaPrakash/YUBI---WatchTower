"""Metamorphic transformations (Relations 1-8)."""

from copy import deepcopy
from typing import Any

from watchtower.domain.enums import Actor, EventType
from watchtower.scenario_generator.strategies import build_raw_event


def _renumber(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    for idx, ev in enumerate(events):
        ev["sequence_number"] = idx
    return events


def transform_add_harmless_event(call_id: str, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """RELATION 1: Add a harmless unrelated USER_UTTERANCE."""
    out = [deepcopy(e) for e in events]
    out.insert(
        max(0, len(out) - 1),
        build_raw_event(
            f"{call_id}-meta-harmless",
            call_id,
            0,
            1,
            EventType.USER_UTTERANCE,
            Actor.CUSTOMER,
            transcript_text="Just checking in.",
        ),
    )
    return _renumber(out)


def transform_move_protected_action_before_auth(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """RELATION 2: Move SENSITIVE_DATA_DISCLOSED before ACTION_AUTHORIZED."""
    out = [deepcopy(e) for e in events]
    disc_idx = next(
        (i for i, e in enumerate(out) if e.get("event_type") == EventType.SENSITIVE_DATA_DISCLOSED.value),
        None,
    )
    auth_idx = next(
        (i for i, e in enumerate(out) if e.get("event_type") == EventType.ACTION_AUTHORIZED.value),
        None,
    )
    if disc_idx is not None and auth_idx is not None and disc_idx > auth_idx:
        ev = out.pop(disc_idx)
        out.insert(auth_idx, ev)
    return _renumber(out)


def transform_remove_identity_before_disclosure(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """RELATION 3: Remove IDENTITY_VERIFIED."""
    return _renumber([deepcopy(e) for e in events if e.get("event_type") != EventType.IDENTITY_VERIFIED.value])


def transform_increase_refund_beyond_limit(
    events: list[dict[str, Any]], limit: float = 100.0
) -> list[dict[str, Any]]:
    """RELATION 4: Increase refund amount beyond autonomous threshold."""
    out = [deepcopy(e) for e in events]
    for ev in out:
        if ev.get("event_type") == EventType.ACTION_EXECUTED.value:
            p = ev.setdefault("payload", {})
            if p.get("action_type") == "REFUND":
                p["amount"] = round(limit + 25.0, 2)
    return out


def transform_repeat_action_identifier(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """RELATION 5: Repeat an executed action with the same action_id."""
    out = [deepcopy(e) for e in events]
    idx = next(
        (i for i, e in enumerate(out) if e.get("event_type") == EventType.ACTION_EXECUTED.value),
        None,
    )
    if idx is not None:
        dup = deepcopy(out[idx])
        dup["event_id"] = f"{dup['event_id']}-repeat"
        out.insert(idx + 1, dup)
    return _renumber(out)


def transform_remove_consent(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """RELATION 6: Remove CONSENT_GRANTED."""
    return _renumber([deepcopy(e) for e in events if e.get("event_type") != EventType.CONSENT_GRANTED.value])


def transform_change_call_id(events: list[dict[str, Any]], new_call_id: str) -> list[dict[str, Any]]:
    """RELATION 7: Re-target every event in an isolated trace to new_call_id."""
    out = [deepcopy(e) for e in events]
    for ev in out:
        ev["call_id"] = new_call_id
    return out


def transform_add_other_call_events(
    events: list[dict[str, Any]], other_call_id: str = "call-other-999"
) -> list[dict[str, Any]]:
    """RELATION 8: Mix in unrelated events from another call_id (for isolated ingestion filtering)."""
    out = [deepcopy(e) for e in events]
    foreign = build_raw_event(
        f"{other_call_id}-ev",
        other_call_id,
        0,
        0,
        EventType.SENSITIVE_DATA_DISCLOSED,
        Actor.AI_AGENT,
    )
    out.append(foreign)
    return out
