"""Typed LangGraph workflow state schema."""

from typing import Any, TypedDict


class AuditWorkflowState(TypedDict, total=False):
    """State passed through the 11-node WatchTower LangGraph workflow."""

    call_id: str
    run_id: str
    thread_id: str
    scenario_id: str | None
    policy_version: str
    dataset_version: str
    raw_events: list[dict[str, Any]]
    normalized_trace_dict: dict[str, Any]
    engine_a_result_dict: dict[str, Any]
    engine_b_result_dict: dict[str, Any]
    audit_result_dict: dict[str, Any]
    final_status: str
    expected_status: str | None
    expected_match: bool | None
    route: str
    review_decision: str | None
    review_explanation: str | None
    reviewer_id: str | None
    regression_case_id: str | None
    workflow_status: str
