"""Shared pytest fixtures for WatchTower tests."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from watchtower.domain.enums import Actor, EventSource, EventType
from watchtower.domain.policies import PolicySet
from watchtower.policies.loader import load_policy_set


@pytest.fixture(scope="session")
def default_policy_set() -> PolicySet:
    """Load the default v1.0.0 policy set."""
    return load_policy_set(Path("src/watchtower/policies/definitions/default_v1.yaml"))


def make_event(
    event_id: str,
    call_id: str,
    seq: int,
    offset_s: int,
    event_type: EventType,
    actor: Actor = Actor.SYSTEM,
    payload: dict[str, Any] | None = None,
    transcript_text: str | None = None,
    annotations: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Helper to construct a valid synthetic raw event dictionary."""
    base = datetime(2026, 12, 1, 12, 0, 0, tzinfo=UTC)
    return {
        "event_id": event_id,
        "call_id": call_id,
        "sequence_number": seq,
        "occurred_at": (base + timedelta(seconds=offset_s)).isoformat(),
        "event_type": event_type.value,
        "actor": actor.value,
        "payload": payload or {},
        "schema_version": "1.0",
        "source": EventSource.SIMULATOR.value,
        "transcript_text": transcript_text,
        "annotations": annotations or [],
    }
