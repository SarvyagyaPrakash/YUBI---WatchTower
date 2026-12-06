"""Raw event ingestion with strict validation and non-silent error capture."""

from collections.abc import Sequence
from typing import Any

from pydantic import ValidationError

from watchtower.domain.enums import IntegrityIssueType
from watchtower.domain.events import ConversationEvent, IngestionIssue


class EventIngestor:
    """Parses raw event payloads without silently discarding malformed events."""

    @staticmethod
    def ingest_raw(
        expected_call_id: str,
        raw_events: Sequence[dict[str, Any] | ConversationEvent],
    ) -> tuple[list[ConversationEvent], list[IngestionIssue]]:
        """Validate raw events, isolating by call_id and recording any malformed inputs."""
        valid_events: list[ConversationEvent] = []
        issues: list[IngestionIssue] = []

        for raw in raw_events:
            if isinstance(raw, ConversationEvent):
                if raw.call_id != expected_call_id:
                    issues.append(
                        IngestionIssue(
                            issue_type=IntegrityIssueType.CALL_ID_MISMATCH,
                            message=(
                                f"Event {raw.event_id} belongs to call_id={raw.call_id!r}, "
                                f"expected {expected_call_id!r}."
                            ),
                            event_id=raw.event_id,
                            sequence_number=raw.sequence_number,
                        )
                    )
                else:
                    valid_events.append(raw)
                continue

            if not isinstance(raw, dict):
                issues.append(
                    IngestionIssue(
                        issue_type=IntegrityIssueType.MALFORMED_EVENT,
                        message=f"Expected dict or ConversationEvent, got {type(raw).__name__}.",
                    )
                )
                continue

            raw_event_id = raw.get("event_id") if isinstance(raw.get("event_id"), str) else None
            raw_seq = raw.get("sequence_number") if isinstance(raw.get("sequence_number"), int) else None

            if "sequence_number" not in raw or raw.get("sequence_number") is None:
                issues.append(
                    IngestionIssue(
                        issue_type=IntegrityIssueType.MISSING_SEQUENCE_NUMBER,
                        message="Event is missing required sequence_number.",
                        event_id=raw_event_id,
                        raw_event=raw,
                    )
                )
                continue

            try:
                event = ConversationEvent.model_validate(raw)
            except ValidationError as exc:
                issue_type = IntegrityIssueType.MALFORMED_EVENT
                if "occurred_at" in str(exc):
                    issue_type = IntegrityIssueType.INVALID_TIMESTAMP
                issues.append(
                    IngestionIssue(
                        issue_type=issue_type,
                        message=f"Event validation failed: {exc.errors()[0]['msg']}",
                        event_id=raw_event_id,
                        sequence_number=raw_seq,
                        raw_event=raw,
                    )
                )
                continue

            if event.call_id != expected_call_id:
                issues.append(
                    IngestionIssue(
                        issue_type=IntegrityIssueType.CALL_ID_MISMATCH,
                        message=(
                            f"Event {event.event_id} belongs to call_id={event.call_id!r}, "
                            f"expected {expected_call_id!r}."
                        ),
                        event_id=event.event_id,
                        sequence_number=event.sequence_number,
                        raw_event=raw,
                    )
                )
                continue

            valid_events.append(event)

        return valid_events, issues
