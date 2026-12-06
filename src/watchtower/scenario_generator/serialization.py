"""Deterministic JSON serialization for generated scenarios and regression cases."""

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from watchtower.domain.enums import FinalAuditStatus
from watchtower.scenario_generator.generator import GeneratedScenario


def save_scenario_artifact(scenario: GeneratedScenario, path: Path | str) -> None:
    """Serialize a GeneratedScenario to JSON."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = asdict(scenario)
    payload["expected_status"] = scenario.expected_status.value
    payload["expected_violations"] = list(scenario.expected_violations)
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_scenario_artifact(path: Path | str) -> GeneratedScenario:
    """Deserialize a GeneratedScenario from JSON."""
    data: dict[str, Any] = json.loads(Path(path).read_text(encoding="utf-8"))
    return GeneratedScenario(
        scenario_id=data["scenario_id"],
        scenario_category=data["scenario_category"],
        call_id=data["call_id"],
        event_trace=data["event_trace"],
        policy_version=data["policy_version"],
        scenario_seed=data["scenario_seed"],
        expected_status=FinalAuditStatus(data["expected_status"]),
        expected_violations=tuple(data["expected_violations"]),
        generation_method=data["generation_method"],
        difficulty_level=data["difficulty_level"],
        metadata=data.get("metadata", {}),
    )
