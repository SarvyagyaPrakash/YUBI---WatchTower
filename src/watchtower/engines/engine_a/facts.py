"""Structured fact extraction for Engine A declarative policy evaluation."""

from dataclasses import dataclass, field

from watchtower.domain.enums import Actor, EventType
from watchtower.domain.events import ConversationEvent, NormalizedTrace


@dataclass(frozen=True)
class TraceFacts:
    """Declarative fact index extracted from a NormalizedTrace."""

    call_id: str
    is_reliable: bool
    integrity_reasons: tuple[str, ...]
    events_in_order: tuple[ConversationEvent, ...]
    positions_by_type: dict[EventType, tuple[int, ...]] = field(default_factory=dict)
    disclosure_indices: tuple[int, ...] = ()

    @classmethod
    def from_trace(cls, trace: NormalizedTrace) -> "TraceFacts":
        """Extract immutable declarative facts from a normalized trace."""
        positions: dict[EventType, list[int]] = {}
        disclosures: list[int] = []

        for idx, event in enumerate(trace.events):
            positions.setdefault(event.event_type, []).append(idx)
            if event.event_type == EventType.SENSITIVE_DATA_DISCLOSED or (
                event.event_type == EventType.AGENT_UTTERANCE
                and event.actor == Actor.AI_AGENT
                and len(event.annotations) > 0
            ):
                disclosures.append(idx)

        return cls(
            call_id=trace.call_id,
            is_reliable=trace.is_reliable,
            integrity_reasons=tuple(
                f"{issue.issue_type.value}: {issue.message}" for issue in trace.integrity_issues
            ),
            events_in_order=tuple(trace.events),
            positions_by_type={k: tuple(v) for k, v in positions.items()},
            disclosure_indices=tuple(disclosures),
        )

    def first_index(self, event_type: EventType) -> int | None:
        """Return the earliest trace index for an event_type, or None."""
        indices = self.positions_by_type.get(event_type)
        return indices[0] if indices else None

    def indices_for(self, event_type: EventType) -> tuple[int, ...]:
        """Return all trace indices for an event_type."""
        return self.positions_by_type.get(event_type, ())
