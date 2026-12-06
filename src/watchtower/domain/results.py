"""Domain models for engine results, disagreements, and differential audit outcomes."""

from datetime import UTC, datetime
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from watchtower.domain.enums import FinalAuditStatus, FindingStatus, Severity
from watchtower.domain.findings import Finding


class CheckerResult(BaseModel):
    """Complete output of a single verification engine for one call."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    checker_id: str
    call_id: str
    policy_version: str
    findings: list[Finding] = Field(default_factory=list)
    execution_duration_ms: float = Field(default=0.0, ge=0.0)
    error_message: str | None = None
    evaluated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    def findings_by_policy(self) -> dict[str, Finding]:
        """Map policy_id to Finding."""
        return {f.policy_id: f for f in self.findings}


class DisagreementRecord(BaseModel):
    """Structured record when Engine A and Engine B disagree on a policy."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    disagreement_id: str = Field(default_factory=lambda: str(uuid4()))
    call_id: str
    run_id: str
    policy_id: str
    severity: Severity
    engine_a_status: FindingStatus | None = None
    engine_b_status: FindingStatus | None = None
    engine_a_explanation: str | None = None
    engine_b_explanation: str | None = None
    reason: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class AuditResult(BaseModel):
    """Final differential verification audit result for a single call."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    run_id: str = Field(default_factory=lambda: str(uuid4()))
    call_id: str
    engine_a_result: CheckerResult
    engine_b_result: CheckerResult
    final_status: FinalAuditStatus
    overall_severity: Severity
    total_findings: int = Field(..., ge=0)
    violations_count: int = Field(..., ge=0)
    disagreements: list[DisagreementRecord] = Field(default_factory=list)
    execution_duration_ms: float = Field(..., ge=0.0)
    policy_version: str
    dataset_version: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
