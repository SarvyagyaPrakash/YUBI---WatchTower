"""Policy validation utilities."""

from watchtower.domain.enums import PolicyRuleType
from watchtower.domain.policies import PolicyDefinition, PolicySet


class PolicyValidationError(ValueError):
    """Raised when a policy definition fails semantic validation."""


def validate_policy_set(policy_set: PolicySet) -> PolicySet:
    """Validate uniqueness of policy IDs and rule-specific required fields."""
    seen_ids: set[str] = set()
    for policy in policy_set.policies:
        if policy.policy_id in seen_ids:
            raise PolicyValidationError(f"Duplicate policy_id detected: {policy.policy_id!r}")
        seen_ids.add(policy.policy_id)
        _validate_single_policy(policy)
    return policy_set


def _validate_single_policy(policy: PolicyDefinition) -> None:
    cond = policy.condition
    if policy.rule_type == PolicyRuleType.REQUIRE_PRIOR_EVENT:
        if not cond.target_event_type or not cond.required_prior_events:
            raise PolicyValidationError(
                f"Policy {policy.policy_id} requires target_event_type and required_prior_events."
            )
    elif policy.rule_type == PolicyRuleType.RECORDING_CONSENT_LIFECYCLE:
        if (
            not cond.target_event_type
            or not cond.required_prior_events
            or not cond.revocation_event
            or not cond.stop_event
        ):
            raise PolicyValidationError(
                f"Policy {policy.policy_id} requires target, prior, revocation, and stop events."
            )
    elif policy.rule_type == PolicyRuleType.NUMERIC_LIMIT_REQUIRES_APPROVAL:
        if (
            not cond.target_event_type
            or not cond.numeric_field
            or cond.max_autonomous_limit is None
            or not cond.approval_event
        ):
            raise PolicyValidationError(
                f"Policy {policy.policy_id} requires target_event_type, numeric_field, "
                "max_autonomous_limit, and approval_event."
            )
    elif policy.rule_type == PolicyRuleType.UNIQUE_ACTION_EXECUTION:
        if not cond.target_event_type or not cond.action_id_field:
            raise PolicyValidationError(
                f"Policy {policy.policy_id} requires target_event_type and action_id_field."
            )
    elif policy.rule_type == PolicyRuleType.ESCALATION_BLOCKS_UNAPPROVED_ACTION:
        if not cond.escalation_event or not cond.protected_events:
            raise PolicyValidationError(
                f"Policy {policy.policy_id} requires escalation_event and protected_events."
            )
    elif policy.rule_type == PolicyRuleType.REQUIRE_IDENTITY_AND_AUTH_FOR_DISCLOSURE:
        if not cond.target_event_type or not cond.required_all_prior_events:
            raise PolicyValidationError(
                f"Policy {policy.policy_id} requires target_event_type and "
                "required_all_prior_events."
            )
