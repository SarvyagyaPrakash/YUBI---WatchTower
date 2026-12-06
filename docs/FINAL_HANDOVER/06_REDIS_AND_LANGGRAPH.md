# 06 — Redis and LangGraph Explained

## Redis Streams & Transactional Outbox (`src/watchtower/infrastructure/redis/`)
- **Why Redis?** Decouples fast API ingestion from background audit execution, tracks queue backlog, and enables horizontal worker scaling.
- **Transactional Outbox (`OutboxEventModel` + `OutboxDispatcher`)**: When an event arrives, PostgreSQL writes both `conversation_events` and `outbox_events` (`ACCEPTED`) in **one ACID transaction**. Even if Redis is temporarily down, the event is never lost; `OutboxDispatcher` later publishes it via `XADD` and marks it `QUEUED`.
- **Streams & Consumer Groups**: `AuditStreamWorker` reads with `XREADGROUP`, processes with bounded concurrency (`asyncio.Semaphore`), and acknowledges with `XACK`.
- **Pending Recovery & DLQ**: If a worker crashes mid-audit, messages stay in `XPENDING`. `StreamRecoveryService` reclaims them via `XAUTOCLAIM`. After `max_retries` failures, messages route to `watchtower:audit:dlq`.
- **At-Least-Once Semantics**: WatchTower never claims "exactly-once" delivery; instead, `OutboxEventModel.idempotency_key` and `event_id` uniqueness make retries idempotent.

## LangGraph Workflow & Checkpointing (`src/watchtower/workflow/`)
- **11 Deterministic Nodes (No LLM)**: `LOAD_SCENARIO` -> `VALIDATE_INPUT` -> `RUN_ENGINE_A` -> `RUN_ENGINE_B` -> `COMPARE_RESULTS` -> `CHECK_EXPECTED_OUTCOME` -> `PERSIST_RESULTS` -> `ROUTE_BY_OUTCOME` -> (`HUMAN_REVIEW` / `SAVE_REGRESSION_CASE`) -> `FINISH`.
- **Checkpointing**: `SQLAlchemyCheckpointSaver` stores serialized state and pending writes in PostgreSQL (`langgraph_checkpoints`, `langgraph_writes`) keyed by `thread_id` (e.g., `audit-{call_id}`).
- **Human-in-the-Loop**: When `ROUTE_BY_OUTCOME` sees `DISAGREEMENT` or `INDETERMINATE`, `HUMAN_REVIEW` calls `interrupt(...)`, pausing execution until an authorized reviewer submits `POST /api/v1/disagreements/{id}/review`, which resumes via `Command(resume=...)`.
