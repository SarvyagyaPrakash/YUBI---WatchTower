"""API request and response Pydantic schemas."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from watchtower.domain.calls import CallRecord
from watchtower.domain.events import IngestionIssue
from watchtower.domain.findings import Finding
from watchtower.domain.policies import PolicySet
from watchtower.domain.results import AuditResult, DisagreementRecord


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str
    service: str = "watchtower"
    version: str = "0.1.0"
    policy_version: str


class EventIngestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    events: list[dict[str, Any]] = Field(..., min_length=1)


class EventIngestResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    call_id: str
    inserted_count: int
    deduplicated_count: int
    integrity_issues: list[IngestionIssue] = Field(default_factory=list)


class AuditRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preexisting_issues: list[IngestionIssue] = Field(default_factory=list)


class CallCreateResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    call: CallRecord


class FindingsListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    call_id: str
    total: int
    findings: list[Finding]


class DisagreementsListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total: int
    disagreements: list[DisagreementRecord]


class PoliciesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy_set: PolicySet


class DemoRunItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario_id: str
    title: str
    call_id: str
    run_id: str
    final_status: str
    expected_final_status: str
    matches_expected: bool
    violations_count: int
    disagreements_count: int
    execution_duration_ms: float


class DemoRunResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversations_processed: int
    all_matched_expected: bool
    total_execution_time_ms: float
    results: list[DemoRunItem]
    audit_results: list[AuditResult]
