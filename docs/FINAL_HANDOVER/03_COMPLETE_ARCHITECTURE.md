# 03 — Complete Architecture

## High-Level System Architecture

```mermaid
flowchart TD
    UI["React Web App (Vite :5173)"] -->|"REST + SSE"| API["FastAPI Backend (:8000)"]
    API -->|"Events + Outbox (ACID)"| PG["PostgreSQL (:5432)"]
    API -->|"SSE Status Stream"| UI
    Dispatcher["OutboxDispatcher"] -->|"Poll ACCEPTED"| PG
    Dispatcher -->|"XADD"| Redis["Redis Streams (:6379)"]
    Redis -->|"XREADGROUP"| Worker["AuditStreamWorker"]
    Worker -->|"11-Node Workflow"| LG["LangGraph + Checkpointer"]
    LG --> EA["Engine A (Declarative)"]
    LG --> EB["Engine B (State Machine)"]
    EA --> Comp["DifferentialComparator"]
    EB --> Comp
    Comp -->|"Persist Findings & Disagreements"| PG
    LG -->|"DISAGREEMENT / INDETERMINATE"| HR["HUMAN_REVIEW (interrupt)"]
    HR -->|"POST /disagreements/{id}/review"| API
```

## Key Lifecycles
1. **Event Lifecycle**: `POST /api/v1/calls/{call_id}/events` -> Pydantic validation -> `conversation_events` + `outbox_events` (`ACCEPTED`) in one transaction -> `OutboxDispatcher` -> `XADD` (`QUEUED`).
2. **Audit Lifecycle**: `AuditStreamWorker` (`XREADGROUP`) -> `WatchTowerAuditWorkflow` (`LOAD_SCENARIO` -> `VALIDATE_INPUT` -> `RUN_ENGINE_A` -> `RUN_ENGINE_B` -> `COMPARE_RESULTS` -> `CHECK_EXPECTED_OUTCOME` -> `PERSIST_RESULTS` -> `ROUTE_BY_OUTCOME`) -> `XACK`.
3. **Human-Review Lifecycle**: On `DISAGREEMENT` or `INDETERMINATE`, `ROUTE_BY_OUTCOME` routes to `HUMAN_REVIEW`, calling `interrupt(...)` and saving a checkpoint in `langgraph_checkpoints` + `langgraph_writes`. An authorized reviewer submits `POST /api/v1/disagreements/{id}/review`, which persists an immutable `HumanReviewModel` and calls `Command(resume=...)`.
