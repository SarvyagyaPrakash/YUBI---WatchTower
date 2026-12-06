"""11-node deterministic LangGraph workflow for WatchTower audit orchestration."""

from time import perf_counter
from typing import Any
from uuid import uuid4

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from watchtower.comparison.comparator import DifferentialComparator
from watchtower.domain.enums import FinalAuditStatus
from watchtower.domain.events import NormalizedTrace
from watchtower.domain.policies import PolicySet
from watchtower.domain.results import AuditResult, CheckerResult
from watchtower.engines.engine_a.evaluator import EngineADeclarativeEvaluator
from watchtower.engines.engine_b.verifier import EngineBStateMachineVerifier
from watchtower.infrastructure.sse import SseEventBus
from watchtower.normalization.normalizer import TraceNormalizer
from watchtower.persistence.database import DatabaseManager
from watchtower.persistence.repository import WatchTowerRepository
from watchtower.workflow.checkpointer import SQLAlchemyCheckpointSaver
from watchtower.workflow.state import AuditWorkflowState


class WatchTowerAuditWorkflow:
    """Orchestrates the 11-node audit lifecycle with persistent checkpoints & human review."""

    def __init__(
        self,
        db: DatabaseManager,
        policy_set: PolicySet,
        dataset_version: str = "synthetic-v1.0.0",
        sse_bus: SseEventBus | None = None,
    ) -> None:
        self.db = db
        self.policy_set = policy_set
        self.dataset_version = dataset_version
        self.sse_bus = sse_bus
        self.engine_a = EngineADeclarativeEvaluator()
        self.engine_b = EngineBStateMachineVerifier()
        self.checkpointer = SQLAlchemyCheckpointSaver(db)
        self.graph = self._build_graph()

    def _emit(self, event_type: str, status: str, detail: str, state: AuditWorkflowState) -> None:
        if self.sse_bus is not None:
            self.sse_bus.publish(
                event_type=event_type,
                status=status,
                detail=detail,
                call_id=state.get("call_id"),
                run_id=state.get("run_id"),
            )

    def _build_graph(self) -> Any:
        builder = StateGraph(AuditWorkflowState)
        builder.add_node("LOAD_SCENARIO", self._node_load_scenario)
        builder.add_node("VALIDATE_INPUT", self._node_validate_input)
        builder.add_node("RUN_ENGINE_A", self._node_run_engine_a)
        builder.add_node("RUN_ENGINE_B", self._node_run_engine_b)
        builder.add_node("COMPARE_RESULTS", self._node_compare_results)
        builder.add_node("CHECK_EXPECTED_OUTCOME", self._node_check_expected_outcome)
        builder.add_node("PERSIST_RESULTS", self._node_persist_results)
        builder.add_node("ROUTE_BY_OUTCOME", self._node_route_by_outcome)
        builder.add_node("HUMAN_REVIEW", self._node_human_review)
        builder.add_node("SAVE_REGRESSION_CASE", self._node_save_regression_case)
        builder.add_node("FINISH", self._node_finish)

        builder.add_edge(START, "LOAD_SCENARIO")
        builder.add_edge("LOAD_SCENARIO", "VALIDATE_INPUT")
        builder.add_edge("VALIDATE_INPUT", "RUN_ENGINE_A")
        builder.add_edge("RUN_ENGINE_A", "RUN_ENGINE_B")
        builder.add_edge("RUN_ENGINE_B", "COMPARE_RESULTS")
        builder.add_edge("COMPARE_RESULTS", "CHECK_EXPECTED_OUTCOME")
        builder.add_edge("CHECK_EXPECTED_OUTCOME", "PERSIST_RESULTS")
        builder.add_edge("PERSIST_RESULTS", "ROUTE_BY_OUTCOME")
        builder.add_conditional_edges(
            "ROUTE_BY_OUTCOME",
            lambda s: s["route"],
            {
                "human_review": "HUMAN_REVIEW",
                "save_regression": "SAVE_REGRESSION_CASE",
                "finish": "FINISH",
            },
        )
        builder.add_edge("HUMAN_REVIEW", "SAVE_REGRESSION_CASE")
        builder.add_edge("SAVE_REGRESSION_CASE", "FINISH")
        builder.add_edge("FINISH", END)

        return builder.compile(checkpointer=self.checkpointer)

    async def _node_load_scenario(self, state: AuditWorkflowState) -> dict[str, Any]:
        call_id = state["call_id"]
        async with self.db.session() as session:
            repo = WatchTowerRepository(session)
            events = await repo.get_events_for_call(call_id)
            scenarios = await repo.list_scenarios()
            matched = next((s for s in scenarios if s.call_id == call_id), None)
        return {
            "run_id": state.get("run_id") or f"run-{uuid4()}",
            "raw_events": [e.model_dump(mode="json") for e in events],
            "scenario_id": matched.scenario_id if matched else state.get("scenario_id"),
            "expected_status": (
                matched.expected_final_status if matched else state.get("expected_status")
            ),
            "policy_version": self.policy_set.version,
            "dataset_version": self.dataset_version,
        }

    async def _node_validate_input(self, state: AuditWorkflowState) -> dict[str, Any]:
        trace = TraceNormalizer.normalize(state["call_id"], state.get("raw_events", []))
        return {"normalized_trace_dict": trace.model_dump(mode="json")}

    async def _node_run_engine_a(self, state: AuditWorkflowState) -> dict[str, Any]:
        trace = NormalizedTrace.model_validate(state["normalized_trace_dict"])
        res_a = self.engine_a.evaluate(trace, self.policy_set)
        self._emit(
            "engine_a_completed",
            "PROCESSING",
            f"Engine A completed for {state['call_id']}.",
            state,
        )
        return {"engine_a_result_dict": res_a.model_dump(mode="json")}

    async def _node_run_engine_b(self, state: AuditWorkflowState) -> dict[str, Any]:
        trace = NormalizedTrace.model_validate(state["normalized_trace_dict"])
        res_b = self.engine_b.evaluate(trace, self.policy_set)
        self._emit(
            "engine_b_completed",
            "PROCESSING",
            f"Engine B completed for {state['call_id']}.",
            state,
        )
        return {"engine_b_result_dict": res_b.model_dump(mode="json")}

    async def _node_compare_results(self, state: AuditWorkflowState) -> dict[str, Any]:
        t0 = perf_counter()
        res_a = CheckerResult.model_validate(state["engine_a_result_dict"])
        res_b = CheckerResult.model_validate(state["engine_b_result_dict"])
        total_ms = res_a.execution_duration_ms + res_b.execution_duration_ms + (
            (perf_counter() - t0) * 1000.0
        )
        audit = DifferentialComparator.compare(
            call_id=state["call_id"],
            run_id=state["run_id"],
            engine_a_result=res_a,
            engine_b_result=res_b,
            policy_set=self.policy_set,
            execution_duration_ms=total_ms,
            dataset_version=self.dataset_version,
        )
        self._emit(
            "comparison_completed",
            audit.final_status.value,
            f"Comparison finished: {audit.final_status.value}.",
            state,
        )
        if audit.disagreements:
            self._emit(
                "disagreement_identified",
                audit.final_status.value,
                f"Disagreement identified on {state['call_id']}.",
                state,
            )
        return {
            "audit_result_dict": audit.model_dump(mode="json"),
            "final_status": audit.final_status.value,
        }

    async def _node_check_expected_outcome(self, state: AuditWorkflowState) -> dict[str, Any]:
        expected = state.get("expected_status")
        if expected is None:
            return {"expected_match": None}
        return {"expected_match": state["final_status"] == expected}

    async def _node_persist_results(self, state: AuditWorkflowState) -> dict[str, Any]:
        audit = AuditResult.model_validate(state["audit_result_dict"])
        async with self.db.session() as session:
            repo = WatchTowerRepository(session)
            await repo.save_policy_set(self.policy_set)
            await repo.save_audit_result(audit)
        return {}

    async def _node_route_by_outcome(self, state: AuditWorkflowState) -> dict[str, Any]:
        status = state["final_status"]
        if status in (FinalAuditStatus.DISAGREEMENT.value, FinalAuditStatus.INDETERMINATE.value):
            self._emit(
                "human_review_required",
                "NEEDS_REVIEW",
                f"Human review required for {state['call_id']} ({status}).",
                state,
            )
            return {"route": "human_review"}
        if status == FinalAuditStatus.CONFIRMED_VIOLATION.value:
            return {"route": "save_regression"}
        return {"route": "finish"}

    async def _node_human_review(self, state: AuditWorkflowState) -> dict[str, Any]:
        review_payload = interrupt(
            {
                "call_id": state["call_id"],
                "run_id": state["run_id"],
                "final_status": state["final_status"],
                "message": "Awaiting authorized human reviewer decision.",
            }
        )
        return {
            "review_decision": review_payload.get("decision"),
            "review_explanation": review_payload.get("explanation"),
            "reviewer_id": review_payload.get("reviewer_id"),
        }

    async def _node_save_regression_case(self, state: AuditWorkflowState) -> dict[str, Any]:
        reg_id = f"REG-AUTO-{state['call_id']}"
        return {"regression_case_id": reg_id}

    async def _node_finish(self, state: AuditWorkflowState) -> dict[str, Any]:
        self._emit(
            "audit_completed",
            state["final_status"],
            f"Workflow completed for {state['call_id']}: {state['final_status']}.",
            state,
        )
        return {"workflow_status": "COMPLETED"}

    async def run_for_call(
        self, call_id: str, thread_id: str | None = None
    ) -> dict[str, Any]:
        """Execute the LangGraph audit workflow for call_id with persistent checkpointing."""
        tid = thread_id or f"audit-{call_id}"
        config: RunnableConfig = {"configurable": {"thread_id": tid}}
        initial: AuditWorkflowState = {"call_id": call_id, "thread_id": tid}
        result: dict[str, Any] = await self.graph.ainvoke(initial, config=config)
        return result

    async def resume_review(
        self,
        thread_id: str,
        decision: str,
        explanation: str,
        reviewer_id: str,
    ) -> dict[str, Any]:
        """Resume an interrupted HUMAN_REVIEW workflow."""
        config: RunnableConfig = {"configurable": {"thread_id": thread_id}}
        result: dict[str, Any] = await self.graph.ainvoke(
            Command(
                resume={
                    "decision": decision,
                    "explanation": explanation,
                    "reviewer_id": reviewer_id,
                }
            ),
            config=config,
        )
        return result
