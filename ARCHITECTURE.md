# WatchTower Architecture

WatchTower is organized around one constraint: **nothing inside the verification pipeline is allowed to guess.** Every step from raw event ingestion to human review is deterministic, typed, and persisted.

---

## Data Flow & Component Map

1. **Ingestion & Normalization (`src/watchtower/ingestion/`, `normalization/`)**
   - `EventIngestor` validates Pydantic v2 models (`ConversationEvent`), requires timezone-aware UTC `occurred_at`, and checks `call_id` isolation. Malformed payloads are captured as `IngestionIssue`s rather than silently dropped.
   - `TraceNormalizer` deduplicates identical `event_id`s, flags conflicting `event_id`s or colliding `sequence_number`s, and sorts strictly by `(sequence_number, occurred_at, event_id)`. Any unreliable or empty trace gets `is_reliable=False`.

2. **Policy Loader (`src/watchtower/policies/`)**
   - Reads `default_v1.yaml` with `yaml.safe_load` (never `eval()`), validating 6 invariants (`INV-001`–`INV-006`) via `PolicyDefinition` schemas.

3. **Two Isolated Verification Engines (`src/watchtower/engines/`)**
   - **Engine A (`engine_a/`)**: Builds `TraceFacts` (index positions per `EventType`) and evaluates declarative predicates.
   - **Engine B (`engine_b/`)**: Replays the trace event-by-event through `ConversationState` transitions.
   - Neither engine imports the other (enforced by AST tests in `tests/unit/test_engine_isolation.py`).

4. **Differential Comparison & Oracle (`src/watchtower/comparison/`, `scenario_generator/labeling.py`)**
   - `DifferentialComparator` matches Engine A & B findings on `(call_id, policy_id)` and outputs `VERIFIED`, `CONFIRMED_VIOLATION`, `DISAGREEMENT`, or `INDETERMINATE`.
   - `IndependentOracle` computes ground-truth expectations separately so engine accuracy (precision/recall/F1) is never confused with engine agreement.

5. **PostgreSQL, Transactional Outbox & Redis Streams (`persistence/`, `infrastructure/redis/`)**
   - `POST /api/v1/calls/{call_id}/events` writes `conversation_events` and `outbox_events` (`ACCEPTED`) in one ACID transaction.
   - `OutboxDispatcher` publishes pending rows to Redis Streams (`XADD` -> `QUEUED`); `AuditStreamWorker` consumes with `XREADGROUP`, retries up to 3 times, routes permanent failures to `watchtower:audit:dlq`, and `StreamRecoveryService` reclaims stalled messages via `XAUTOCLAIM`.
   - If Redis or PostgreSQL is absent locally, `InMemoryStreamStore` and `aiosqlite` act as explicit fallbacks.

6. **LangGraph Orchestration (`src/watchtower/workflow/`)**
   - 11 deterministic nodes: `LOAD_SCENARIO` → `VALIDATE_INPUT` → `RUN_ENGINE_A` → `RUN_ENGINE_B` → `COMPARE_RESULTS` → `CHECK_EXPECTED_OUTCOME` → `PERSIST_RESULTS` → `ROUTE_BY_OUTCOME` → (`HUMAN_REVIEW` / `SAVE_REGRESSION_CASE`) → `FINISH`.
   - `SQLAlchemyCheckpointSaver` stores serialized state and `pending_writes` in `langgraph_checkpoints` and `langgraph_writes`, allowing `interrupt()` and `Command(resume=...)` to survive worker restarts.

7. **React Frontend (`frontend/`)**
   - Talks only to FastAPI over REST + Server-Sent Events (`/api/v1/events/stream`). Never touches Redis or PostgreSQL directly.

---

## Failure Modes (Fail-Closed by Design)
- **Corrupt / Empty Trace:** Both engines return `INDETERMINATE` (never `PASS`).
- **Engine Exception:** Caught in `AuditService._safe_run_engine`; converted to `INDETERMINATE`.
- **Database Outage:** FastAPI returns HTTP `503` (`"Persistence failure occurred; audit result was not recorded as PASS."`).
