"""Safe YAML/JSON policy loader (never uses eval or arbitrary code execution)."""

from pathlib import Path

import yaml

from watchtower.domain.policies import PolicySet
from watchtower.policies.validator import validate_policy_set


class PolicyLoadError(RuntimeError):
    """Raised when a policy file cannot be read or parsed."""


def load_policy_set(path: Path | str) -> PolicySet:
    """Load and validate a versioned PolicySet from a YAML or JSON file."""
    policy_path = Path(path)
    if not policy_path.exists():
        raise PolicyLoadError(f"Policy file not found: {policy_path}")

    try:
        raw_text = policy_path.read_text(encoding="utf-8")
        data = yaml.safe_load(raw_text)
    except (OSError, yaml.YAMLError) as exc:
        raise PolicyLoadError(f"Failed to parse policy file {policy_path}: {exc}") from exc

    if not isinstance(data, dict):
        raise PolicyLoadError(f"Policy file {policy_path} must contain a mapping at the root.")

    policy_set = PolicySet.model_validate(data)
    return validate_policy_set(policy_set)
