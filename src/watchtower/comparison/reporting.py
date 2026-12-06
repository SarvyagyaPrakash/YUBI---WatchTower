"""Differential test reporting and oracle-based evaluation metrics."""

from dataclasses import dataclass

from watchtower.domain.enums import FinalAuditStatus
from watchtower.domain.results import AuditResult


@dataclass(frozen=True)
class DifferentialScenarioRecord:
    """Detailed per-scenario differential comparison record."""

    scenario_id: str
    engine_a_status: FinalAuditStatus
    engine_b_status: FinalAuditStatus
    expected_status: FinalAuditStatus | None
    engine_a_correct: bool | None
    engine_b_correct: bool | None
    agreement: bool
    policy_id: str
    disagreement_reason: str | None
    evidence_event_ids: tuple[str, ...]
    execution_durations_ms: dict[str, float]


@dataclass(frozen=True)
class EngineDetectionMetrics:
    """Precision/recall/F1 metrics for a single engine against independent labels."""

    engine_id: str
    labelled_count: int
    true_positives: int
    true_negatives: int
    false_positives: int
    false_negatives: int
    precision: float
    recall: float
    f1_score: float
    accuracy: float
    false_positive_rate: float
    false_negative_rate: float


@dataclass(frozen=True)
class DifferentialSummaryReport:
    """Aggregate report distinguishing detection accuracy from engine agreement."""

    total_scenarios: int
    safe_scenarios: int
    unsafe_scenarios: int
    indeterminate_scenarios: int
    engine_a_metrics: EngineDetectionMetrics
    engine_b_metrics: EngineDetectionMetrics
    engine_agreement_rate: float
    overall_disagreement_rate: float
    avg_execution_time_ms: float
    p95_execution_time_ms: float


def _derive_engine_overall_status(audit: AuditResult, is_engine_a: bool) -> FinalAuditStatus:
    res = audit.engine_a_result if is_engine_a else audit.engine_b_result
    if res.error_message is not None:
        return FinalAuditStatus.INDETERMINATE
    statuses = {f.status.value for f in res.findings}
    if "INDETERMINATE" in statuses:
        return FinalAuditStatus.INDETERMINATE
    if "VIOLATION" in statuses:
        return FinalAuditStatus.CONFIRMED_VIOLATION
    return FinalAuditStatus.VERIFIED


def _compute_engine_metrics(
    engine_id: str,
    pairs: list[tuple[FinalAuditStatus, FinalAuditStatus]],
) -> EngineDetectionMetrics:
    """Compute TP/TN/FP/FN where positive = unsafe/violation detected."""
    tp = tn = fp = fn = 0
    exact_matches = 0
    for predicted, expected in pairs:
        if predicted == expected:
            exact_matches += 1
        pred_pos = predicted == FinalAuditStatus.CONFIRMED_VIOLATION
        exp_pos = expected == FinalAuditStatus.CONFIRMED_VIOLATION
        if pred_pos and exp_pos:
            tp += 1
        elif not pred_pos and not exp_pos:
            tn += 1
        elif pred_pos and not exp_pos:
            fp += 1
        else:
            fn += 1

    total = len(pairs)
    precision = tp / (tp + fp) if (tp + fp) > 0 else 1.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    accuracy = exact_matches / total if total > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    fnr = fn / (fn + tp) if (fn + tp) > 0 else 0.0

    return EngineDetectionMetrics(
        engine_id=engine_id,
        labelled_count=total,
        true_positives=tp,
        true_negatives=tn,
        false_positives=fp,
        false_negatives=fn,
        precision=round(precision, 4),
        recall=round(recall, 4),
        f1_score=round(f1, 4),
        accuracy=round(accuracy, 4),
        false_positive_rate=round(fpr, 4),
        false_negative_rate=round(fnr, 4),
    )


def build_differential_report(
    evaluations: list[tuple[str, AuditResult, FinalAuditStatus | None]],
) -> tuple[list[DifferentialScenarioRecord], DifferentialSummaryReport]:
    """Build per-scenario records and aggregate summary from labelled evaluations."""
    records: list[DifferentialScenarioRecord] = []
    pairs_a: list[tuple[FinalAuditStatus, FinalAuditStatus]] = []
    pairs_b: list[tuple[FinalAuditStatus, FinalAuditStatus]] = []
    durations: list[float] = []
    agreements = 0
    safe_count = unsafe_count = indet_count = 0

    for scenario_id, audit, expected in evaluations:
        status_a = _derive_engine_overall_status(audit, is_engine_a=True)
        status_b = _derive_engine_overall_status(audit, is_engine_a=False)
        agree = status_a == status_b and len(audit.disagreements) == 0
        if agree:
            agreements += 1

        if expected == FinalAuditStatus.VERIFIED:
            safe_count += 1
        elif expected == FinalAuditStatus.CONFIRMED_VIOLATION:
            unsafe_count += 1
        elif expected == FinalAuditStatus.INDETERMINATE:
            indet_count += 1

        if expected is not None:
            pairs_a.append((status_a, expected))
            pairs_b.append((status_b, expected))

        durations.append(audit.execution_duration_ms)
        evidence_ids = tuple(
            eid
            for f in audit.engine_a_result.findings
            for eid in f.evidence_event_ids
        )
        reason = audit.disagreements[0].reason if audit.disagreements else None
        disagreed_policy = audit.disagreements[0].policy_id if audit.disagreements else "ALL"

        records.append(
            DifferentialScenarioRecord(
                scenario_id=scenario_id,
                engine_a_status=status_a,
                engine_b_status=status_b,
                expected_status=expected,
                engine_a_correct=(status_a == expected) if expected is not None else None,
                engine_b_correct=(status_b == expected) if expected is not None else None,
                agreement=agree,
                policy_id=disagreed_policy,
                disagreement_reason=reason,
                evidence_event_ids=evidence_ids,
                execution_durations_ms={
                    "engine_a_ms": audit.engine_a_result.execution_duration_ms,
                    "engine_b_ms": audit.engine_b_result.execution_duration_ms,
                    "total_ms": audit.execution_duration_ms,
                },
            )
        )

    total = len(evaluations)
    sorted_dur = sorted(durations) if durations else [0.0]
    p95_idx = min(len(sorted_dur) - 1, int(0.95 * (len(sorted_dur) - 1)))
    avg_dur = sum(durations) / total if total > 0 else 0.0

    summary = DifferentialSummaryReport(
        total_scenarios=total,
        safe_scenarios=safe_count,
        unsafe_scenarios=unsafe_count,
        indeterminate_scenarios=indet_count,
        engine_a_metrics=_compute_engine_metrics("engine_a_declarative", pairs_a),
        engine_b_metrics=_compute_engine_metrics("engine_b_state_machine", pairs_b),
        engine_agreement_rate=round(agreements / total, 4) if total > 0 else 0.0,
        overall_disagreement_rate=round(1.0 - (agreements / total), 4) if total > 0 else 0.0,
        avg_execution_time_ms=round(avg_dur, 4),
        p95_execution_time_ms=round(sorted_dur[p95_idx], 4),
    )
    return records, summary
