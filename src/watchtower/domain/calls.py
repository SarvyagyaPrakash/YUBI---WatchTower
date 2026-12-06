"""Domain models for voice calls."""

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CallCreate(BaseModel):
    """Input schema for registering a voice call."""

    model_config = ConfigDict(extra="forbid")

    call_id: str = Field(..., min_length=1, max_length=128)
    agent_id: str = Field(default="synthetic-voice-agent-v1", min_length=1, max_length=128)
    customer_ref: str = Field(default="SYNTH-CUST-000", min_length=1, max_length=128)
    channel: str = Field(default="voice", min_length=1, max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)


class CallRecord(BaseModel):
    """Stored representation of a voice call."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    call_id: str
    agent_id: str
    customer_ref: str
    channel: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
