# WatchTower System Architecture

## 1. Component Responsibilities
- **Ingestion & Normalization (`src/watchtower/ingestion/`, `normalization/`)**: Validates Pydantic v2 event schemas, enforces UTC timestamps and `call_id` isolation, deduplicates identical `event_id`s, flags conflicting `event_id`s or `sequence_number`s, and sorts by `(sequence_number, occurred_at, event_id)`.
- **Policy System (`src/watchtower/policies/`)**: Loads versioned YAML policies (`default_v1.yaml`) using `yaml.safe_load` (zero `eval()`).
- **Engine A (`src/watchtower/engines/engine_a/`)**: Extracts immutable `TraceFacts` and evaluates declarative predicates.
- **Engine B (`src/watchtower/engines/engine_b/`)**: Replays events sequentially through `ConversationState` transitions. Isolated from Engine A (verified via AST import tests).
- **Differential Comparator (`src/watchtower/comparison/`)**: Reconciles Engine A & Engine B findings by `(call_id, policy_id)` into `VERIFIED`, `CONFIRMED_VIOLATION`, `DISAGREEMENT`, or `INDETERMINATE`.
- **PostgreSQL & Transactional Outbox (`src/watchtower/persistence/`)**: Stores calls, events, `outbox_events`, audit runs, findings, disagreements, immutable `human_reviews`, `async_jobs`, and LangGraph checkpoints.
- **Redis Streams (`src/watchtower/infrastructure/redis/`)**: `OutboxDispatcher` publishes `ACCEPTED` outbox rows (`XADD`); `AuditStreamWorker` consumes (`XREADGROUP`) with bounded concurrency, retries, DLQ (`watchtower:audit:dlq`), and `XAUTOCLAIM` crash recovery (with `InMemoryStreamStore` fallback if Redis is unreachable locally).
- **LangGraph Workflow (`src/watchtower/workflow/`)**: 11-node deterministic graph (`LOAD_SCENARIO` -> `VALIDATE_INPUT` -> `RUN_ENGINE_A` -> `RUN_ENGINE_B` -> `COMPARE_RESULTS` -> `CHECK_EXPECTED_OUTCOME` -> `PERSIST_RESULTS` -> `ROUTE_BY_OUTCOME` -> `HUMAN_REVIEW` / `SAVE_REGRESSION_CASE` -> `FINISH`) with `SQLAlchemyCheckpointSaver` supporting `interrupt()` and `Command(resume=...)`.
- **React Frontend (`frontend/`)**: 9-page TypeScript + Vite SPA communicating exclusively with FastAPI over REST and SSE (`/api/v1/events/stream`).

## 2. Failure Handling
- **Unreliable/Empty Traces**: Marked `is_reliable=False` -> both engines return `INDETERMINATE` (never `PASS`).
- **Engine Exceptions**: Caught in `AuditService._safe_run_engine` -> `INDETERMINATE` + `error_message` (never `VERIFIED`).
- **Database Failures**: FastAPI returns HTTP `503` (`"Persistence failure occurred; audit result was not recorded as PASS."`).
- **Worker Crashes / Redis Retries**: Unacknowledged messages are reclaimed via `XAUTOCLAIM`; repeated failures route to `watchtower:audit:dlq`.
