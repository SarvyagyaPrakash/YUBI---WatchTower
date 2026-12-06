"""Deterministic event trace normalization and integrity verification."""

from collections.abc import Sequence
from typing import Any

from watchtower.domain.enums import IntegrityIssueType
from watchtower.domain.events import ConversationEvent, IngestionIssue, NormalizedTrace
from watchtower.ingestion.ingestor import EventIngestor


class TraceNormalizer:
    """Normalizes raw or typed events into a sequence-ordered, integrity-checked trace."""

    @classmethod
    def normalize(
        cls,
        call_id: str,
        raw_events: Sequence[dict[str, Any] | ConversationEvent],
        preexisting_issues: list[IngestionIssue] | None = None,
    ) -> NormalizedTrace:
        """Normalize events for a single call_id.

        Rules enforced:
        - Isolate events by call_id.
        - Duplicate event_id with identical content is idempotent.
        - Duplicate event_id with conflicting content is flagged as an integrity issue.
        - Conflicting sequence_numbers produce an integrity issue.
        - Events are sorted by sequence_number (never arrival order alone).
        - Original event timestamps are preserved.
        - Empty or integrity-compromised traces are marked is_reliable=False.
        """
        valid_events, issues = EventIngestor.ingest_raw(call_id, raw_events)
        if preexisting_issues:
            issues = [*preexisting_issues, *issues]

        seen_by_id: dict[str, ConversationEvent] = {}
        dedup_count = 0

        for event in valid_events:
            existing = seen_by_id.get(event.event_id)
            if existing is None:
                seen_by_id[event.event_id] = event
                continue

            if existing.canonical_content_dict() == event.canonical_content_dict():
                dedup_count += 1
            else:
                issues.append(
                    IngestionIssue(
                        issue_type=IntegrityIssueType.DUPLICATE_EVENT_CONFLICT,
                        message=(
                            f"Duplicate event_id {event.event_id!r} with conflicting content."
                        ),
                        event_id=event.event_id,
                        sequence_number=event.sequence_number,
                    )
                )

        unique_events = list(seen_by_id.values())

        # Detect conflicting sequence numbers across distinct event_ids
        by_seq: dict[int, list[ConversationEvent]] = {}
        for event in unique_events:
            by_seq.setdefault(event.sequence_number, []).append(event)

        for seq, group in sorted(by_seq.items()):
            if len(group) > 1:
                event_ids = ", ".join(e.event_id for e in group)
                issues.append(
                    IngestionIssue(
                        issue_type=IntegrityIssueType.CONFLICTING_SEQUENCE_NUMBER,
                        message=(
                            f"Conflicting events share sequence_number={seq}: {event_ids}."
                        ),
                        sequence_number=seq,
                        event_id=group[0].event_id,
                    )
                )

        if not unique_events and not issues:
            issues.append(
                IngestionIssue(
                    issue_type=IntegrityIssueType.EMPTY_CONVERSATION,
                    message=f"Call {call_id!r} has no conversation events.",
                )
            )
        elif not unique_events:
            # Even if there were malformed events, note empty valid trace
            if not any(i.issue_type == IntegrityIssueType.EMPTY_CONVERSATION for i in issues):
                issues.append(
                    IngestionIssue(
                        issue_type=IntegrityIssueType.EMPTY_CONVERSATION,
                        message=f"Call {call_id!r} has no valid conversation events.",
                    )
                )

        # Deterministic sort by sequence_number, then occurred_at, then event_id
        ordered_events = sorted(
            unique_events,
            key=lambda e: (e.sequence_number, e.occurred_at, e.event_id),
        )

        is_reliable = len(issues) == 0 and len(ordered_events) > 0

        return NormalizedTrace(
            call_id=call_id,
            events=ordered_events,
            integrity_issues=issues,
            duplicate_events_deduplicated=dedup_count,
            is_reliable=is_reliable,
        )
