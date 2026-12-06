"""Domain model for safety verification findings."""

from datetime import UTC, datetime
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from watchtower.domain.enums import FindingStatus, Severity


class Finding(BaseModel):
    """Structured safety decision emitted by an independent verification engine."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    finding_id: str = Field(default_factory=lambda: str(uuid4()))
    call_id: str
    policy_id: str
    checker_id: str
    status: FindingStatus
    severity: Severity
    explanation: str
    evidence_event_ids: list[str] = Field(default_factory=list)
    policy_version: str
    evaluation_timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
