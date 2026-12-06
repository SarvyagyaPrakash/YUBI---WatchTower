"""Permanent regression test runner over version-controlled artifacts."""

import json
from pathlib import Path
from typing import Any

import pytest

from watchtower.domain.enums import FinalAuditStatus
from watchtower.domain.policies import PolicySet
from watchtower.services.audit_service import AuditService

_CASES_DIR = Path("tests/regression/cases")
_CASE_FILES = sorted(_CASES_DIR.glob("*.json"))


@pytest.mark.parametrize("case_file", _CASE_FILES, ids=lambda p: p.stem)
def test_regression_case(case_file: Path, default_policy_set: PolicySet) -> None:
    data: dict[str, Any] = json.loads(case_file.read_text(encoding="utf-8"))
    service = AuditService(policy_set=default_policy_set)
    audit = service.run_verification_in_memory(
        call_id=data["call_id"],
        raw_events=data["event_trace"],
    )

    assert audit.final_status == FinalAuditStatus(data["expected_status"])
    assert audit.disagreements == []
    violated_a = {
        f.policy_id for f in audit.engine_a_result.findings if f.status.value == "VIOLATION"
    }
    violated_b = {
        f.policy_id for f in audit.engine_b_result.findings if f.status.value == "VIOLATION"
    }
    expected_violations = set(data["expected_violations"])
    assert expected_violations.issubset(violated_a)
    assert expected_violations.issubset(violated_b)
