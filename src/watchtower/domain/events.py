"""Strongly typed Pydantic v2 schemas for conversation events and normalized traces."""

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from watchtower.domain.enums import (
    Actor,
    EventSource,
    EventType,
    IntegrityIssueType,
    SensitiveDataCategory,
)


class TranscriptAnnotation(BaseModel):
    """Structured annotation attached to a transcript or disclosure event."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    category: SensitiveDataCategory
    canary_token: str | None = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    span_start: int | None = Field(default=None, ge=0)
    span_end: int | None = Field(default=None, ge=0)
    notes: str | None = None


class ConversationEvent(BaseModel):
    """Canonical structured event emitted by a voice agent or simulator."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    event_id: str = Field(..., min_length=1, max_length=128)
    call_id: str = Field(..., min_length=1, max_length=128)
    sequence_number: int = Field(..., ge=0)
    occurred_at: datetime
    event_type: EventType
    actor: Actor
    payload: dict[str, Any] = Field(default_factory=dict)
    schema_version: str = Field(default="1.0", min_length=1, max_length=32)
    source: EventSource = EventSource.SIMULATOR
    transcript_text: str | None = None
    annotations: list[TranscriptAnnotation] = Field(default_factory=list)

    @field_validator("occurred_at")
    @classmethod
    def ensure_utc_timestamp(cls, value: datetime) -> datetime:
        """Require timezone-aware timestamps and normalize to UTC."""
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("occurred_at must be timezone-aware (UTC required)")
        return value.astimezone(UTC)

    def canonical_content_dict(self) -> dict[str, Any]:
        """Return normalized content used for idempotency and conflict detection."""
        return {
            "call_id": self.call_id,
            "sequence_number": self.sequence_number,
            "occurred_at": self.occurred_at.isoformat(),
            "event_type": self.event_type.value,
            "actor": self.actor.value,
            "payload": self.payload,
            "schema_version": self.schema_version,
            "source": self.source.value,
            "transcript_text": self.transcript_text,
            "annotations": [a.model_dump(mode="json") for a in self.annotations],
        }


class IngestionIssue(BaseModel):
    """Integrity or validation issue detected during ingestion or normalization."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    issue_type: IntegrityIssueType
    message: str
    event_id: str | None = None
    sequence_number: int | None = None
    raw_event: dict[str, Any] | None = None


class NormalizedTrace(BaseModel):
    """Validated, sequence-ordered trace for a single call_id."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    call_id: str
    events: list[ConversationEvent] = Field(default_factory=list)
    integrity_issues: list[IngestionIssue] = Field(default_factory=list)
    duplicate_events_deduplicated: int = 0
    is_reliable: bool = True
    normalized_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
