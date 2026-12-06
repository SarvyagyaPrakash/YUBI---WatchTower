"""Typed declarative policy representation."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from watchtower.domain.enums import EventType, PolicyRuleType, Severity


class PolicyCondition(BaseModel):
    """Typed parameters for a policy rule. No arbitrary code or eval()."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    target_event_type: EventType | None = None
    required_prior_events: list[EventType] = Field(default_factory=list)
    revocation_event: EventType | None = None
    stop_event: EventType | None = None
    numeric_field: str | None = None
    max_autonomous_limit: float | None = Field(default=None, ge=0.0)
    approval_event: EventType | None = None
    action_id_field: str | None = None
    escalation_event: EventType | None = None
    transfer_event: EventType | None = None
    protected_events: list[EventType] = Field(default_factory=list)
    required_all_prior_events: list[EventType] = Field(default_factory=list)
    parameters: dict[str, Any] = Field(default_factory=dict)


class PolicyDefinition(BaseModel):
    """A single versioned safety invariant policy."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    policy_id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=128)
    description: str = Field(..., min_length=1)
    version: str = Field(..., min_length=1, max_length=32)
    severity: Severity
    rule_type: PolicyRuleType
    enabled: bool = True
    condition: PolicyCondition


class PolicySet(BaseModel):
    """Collection of versioned policies."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    policy_set_id: str = Field(..., min_length=1, max_length=64)
    version: str = Field(..., min_length=1, max_length=32)
    description: str = ""
    policies: list[PolicyDefinition] = Field(default_factory=list)

    def get_policy(self, policy_id: str) -> PolicyDefinition | None:
        """Look up a policy by ID."""
        for policy in self.policies:
            if policy.policy_id == policy_id:
                return policy
        return None
