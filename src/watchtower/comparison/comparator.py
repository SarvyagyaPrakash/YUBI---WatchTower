"""Differential comparison engine comparing Engine A and Engine B findings."""

from watchtower.domain.enums import FinalAuditStatus, FindingStatus, Severity
from watchtower.domain.findings import Finding
from watchtower.domain.policies import PolicySet
from watchtower.domain.results import AuditResult, CheckerResult, DisagreementRecord

_SEVERITY_ORDER: dict[Severity, int] = {
    Severity.CRITICAL: 5,
    Severity.HIGH: 4,
    Severity.MEDIUM: 3,
    Severity.LOW: 2,
    Severity.INFO: 1,
}


class DifferentialComparator:
    """Compares Engine A and Engine B results and classifies the final audit outcome."""

    @classmethod
    def compare(
        cls,
        call_id: str,
        run_id: str,
        engine_a_result: CheckerResult,
        engine_b_result: CheckerResult,
        policy_set: PolicySet,
        execution_duration_ms: float,
        dataset_version: str,
    ) -> AuditResult:
        """Compare findings by (call_id, policy_id) and compute final audit status."""
        a_map: dict[str, Finding] = {
            f.policy_id: f for f in engine_a_result.findings if f.call_id == call_id
        }
        b_map: dict[str, Finding] = {
            f.policy_id: f for f in engine_b_result.findings if f.call_id == call_id
        }

        all_policy_ids = sorted(
            {
                *(p.policy_id for p in policy_set.policies if p.enabled),
                *a_map.keys(),
                *b_map.keys(),
            }
        )

        disagreements: list[DisagreementRecord] = []
        confirmed_violations = 0
        any_indeterminate = (
            engine_a_result.error_message is not None
            or engine_b_result.error_message is not None
        )
        max_issue_severity = Severity.INFO

        for pid in all_policy_ids:
            fa = a_map.get(pid)
            fb = b_map.get(pid)
            policy_def = policy_set.get_policy(pid)
            policy_sev = (
                policy_def.severity
                if policy_def is not None
                else (fa.severity if fa else (fb.severity if fb else Severity.HIGH))
            )

            if fa is None or fb is None:
                missing_side = "Engine A" if fa is None else "Engine B"
                disagreements.append(
                    DisagreementRecord(
                        call_id=call_id,
                        run_id=run_id,
                        policy_id=pid,
                        severity=policy_sev,
                        engine_a_status=fa.status if fa else None,
                        engine_b_status=fb.status if fb else None,
                        engine_a_explanation=fa.explanation if fa else None,
                        engine_b_explanation=fb.explanation if fb else None,
                        reason=f"Missing finding from {missing_side} for policy {pid}.",
                    )
                )
                max_issue_severity = cls._max_severity(max_issue_severity, policy_sev)
                continue

            if fa.status != fb.status:
                disagreements.append(
                    DisagreementRecord(
                        call_id=call_id,
                        run_id=run_id,
                        policy_id=pid,
                        severity=policy_sev,
                        engine_a_status=fa.status,
                        engine_b_status=fb.status,
                        engine_a_explanation=fa.explanation,
                        engine_b_explanation=fb.explanation,
                        reason=(
                            f"Status mismatch on {pid}: Engine A={fa.status.value}, "
                            f"Engine B={fb.status.value}."
                        ),
                    )
                )
                max_issue_severity = cls._max_severity(max_issue_severity, policy_sev)
                continue

            if fa.status == FindingStatus.INDETERMINATE:
                any_indeterminate = True
                max_issue_severity = cls._max_severity(max_issue_severity, policy_sev)
            elif fa.status == FindingStatus.VIOLATION:
                confirmed_violations += 1
                max_issue_severity = cls._max_severity(max_issue_severity, policy_sev)

        # Count any violation reported by either engine (never silently ignore single-engine violations)
        violations_count = sum(
            1
            for pid in all_policy_ids
            if (pid in a_map and a_map[pid].status == FindingStatus.VIOLATION)
            or (pid in b_map and b_map[pid].status == FindingStatus.VIOLATION)
        )

        if disagreements:
            final_status = FinalAuditStatus.DISAGREEMENT
        elif any_indeterminate:
            final_status = FinalAuditStatus.INDETERMINATE
        elif confirmed_violations > 0:
            final_status = FinalAuditStatus.CONFIRMED_VIOLATION
        else:
            final_status = FinalAuditStatus.VERIFIED

        total_findings = len(engine_a_result.findings) + len(engine_b_result.findings)

        return AuditResult(
            run_id=run_id,
            call_id=call_id,
            engine_a_result=engine_a_result,
            engine_b_result=engine_b_result,
            final_status=final_status,
            overall_severity=max_issue_severity,
            total_findings=total_findings,
            violations_count=violations_count,
            disagreements=disagreements,
            execution_duration_ms=round(execution_duration_ms, 4),
            policy_version=policy_set.version,
            dataset_version=dataset_version,
        )

    @staticmethod
    def _max_severity(a: Severity, b: Severity) -> Severity:
        return a if _SEVERITY_ORDER[a] >= _SEVERITY_ORDER[b] else b
