"""Deterministic conversation state model for Engine B trace replay."""

from dataclasses import dataclass, field

from watchtower.domain.enums import EventType


@dataclass
class ConversationState:
    """Mutable state reconstructed step-by-step during Engine B event replay."""

    identity_verified: bool = False
    consent_granted: bool = False
    recording_active: bool = False
    revocation_requires_stop_event_id: str | None = None
    escalation_pending: bool = False
    escalation_event_id: str | None = None
    action_authorized: bool = False
    human_approved_all: bool = False
    human_approved_action_ids: set[str] = field(default_factory=set)
    executed_action_ids: dict[str, str] = field(default_factory=dict)
    observed_event_types: set[EventType] = field(default_factory=set)

    # Per-policy tracking during replay
    triggered_policies: set[str] = field(default_factory=set)
    violations: dict[str, tuple[str, list[str]]] = field(default_factory=dict)
    indeterminate: dict[str, tuple[str, list[str]]] = field(default_factory=dict)
    evidence: dict[str, list[str]] = field(default_factory=dict)

    def record_evidence(self, policy_id: str, event_id: str) -> None:
        self.triggered_policies.add(policy_id)
        self.evidence.setdefault(policy_id, []).append(event_id)

    def record_violation(self, policy_id: str, reason: str, event_ids: list[str]) -> None:
        self.triggered_policies.add(policy_id)
        if policy_id not in self.violations:
            self.violations[policy_id] = (reason, list(event_ids))

    def record_indeterminate(self, policy_id: str, reason: str, event_ids: list[str]) -> None:
        self.triggered_policies.add(policy_id)
        if policy_id not in self.indeterminate:
            self.indeterminate[policy_id] = (reason, list(event_ids))
