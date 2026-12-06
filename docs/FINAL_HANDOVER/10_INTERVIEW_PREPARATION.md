# 10 — Interview Preparation

## 30-Second Pitch
"WatchTower is a deterministic, offline-capable differential safety verification framework for autonomous AI voice agents. It normalizes conversation events, runs them through two completely independent engines—a declarative evaluator and a state-machine verifier—flags disagreements for human review via LangGraph, and scales to 100,000 daily calls using PostgreSQL, a transactional outbox, and Redis Streams."

## 60-Second Pitch
"In Problem 4, we have to audit autonomous AI voice agents at 100,000 calls/day without relying on slow or non-deterministic LLM judges. Single-engine checkers hide subtle bugs, and out-of-order telemetry can trick naive checkers into false PASSes. WatchTower solves this with strict sequence-number normalization, two isolated verification engines (Engine A and Engine B), an independent specification oracle for precision/recall, Hypothesis stateful testing, a transactional outbox + Redis Streams worker pipeline, a 11-node LangGraph workflow with persistent human-review interrupts, and a React observability UI."

## 40+ Interview Questions & Answers

### Architecture & Design
1. **Why not use an LLM to judge safety?** LLMs are non-deterministic, slow, costly, and cannot guarantee invariant compliance. WatchTower uses deterministic rules + state machines at ~0.42 ms/call.
2. **Why two independent engines?** Differential verification catches logic bugs when Engine A and Engine B disagree—like `REG-004` (`RECORDING_STOPPED` without start) and `REG-005` (re-escalation).
3. **Does engine agreement prove correctness?** No. Both engines can share a blind spot (`REG-001`, `REG-002`). That is why `IndependentOracle` computes precision/recall separately.
4. **How do you guarantee Engine A and Engine B stay independent?** Separate packages (`engine_a/`, `engine_b/`), different paradigms (fact-set predicates vs. sequential state transitions), and AST import tests (`test_engine_isolation.py`).
5. **What is the difference between a violation, disagreement, and indeterminate?** `CONFIRMED_VIOLATION` = both flag `VIOLATION`; `DISAGREEMENT` = engines return different statuses; `INDETERMINATE` = unreliable trace (missing sequence, collision, engine crash).
6. **Why does WatchTower never return `PASS` on missing metadata or DB failure?** Fail-closed safety: unreliable traces return `INDETERMINATE`; DB failures return HTTP 503.
7. **How is business logic kept out of FastAPI routes?** Routes delegate to `AuditService`, `WatchTowerRepository`, and `WatchTowerAuditWorkflow`.
8. **Why is PostgreSQL the source of truth instead of Redis?** Redis is an in-memory coordination/streaming layer; PostgreSQL provides ACID durability for events, outbox, findings, and reviews.

### Event Ordering, Normalization & Concurrency
9. **Why not sort events by arrival order or timestamp?** Network retries and clock skew (`ADV-E4`) reorder events; `sequence_number` is the authoritative ordering key.
10. **How are duplicate `event_id`s handled?** Identical content = idempotent no-op; conflicting content = `DUPLICATE_EVENT_CONFLICT` -> `INDETERMINATE`.
11. **How are conflicting `sequence_number`s handled?** Flagged as `CONFLICTING_SEQUENCE_NUMBER` -> `INDETERMINATE`.
12. **How did you fix the concurrent `policy_definitions` race condition?** Wrapped policy inserts in SQLAlchemy `begin_nested()` savepoints catching `IntegrityError`.
13. **How do you prevent cross-call contamination?** `EventIngestor` validates `event.call_id == expected_call_id` and flags `CALL_ID_MISMATCH`.
14. **How do you prevent duplicate financial refunds?** `INV-004` tracks `action_id`/`transaction_id` for `SUCCESS` executions while allowing retries after `FAILED`.
15. **What if an unauthorized actor emits `HUMAN_APPROVAL`?** Both engines require `actor == Actor.HUMAN_AGENT` (`REG-002`).

### Redis, Outbox & Reliability
16. **What problem does the transactional outbox solve?** Eliminates dual-write inconsistency if the process crashes between committing to PostgreSQL and publishing to Redis.
17. **What happens if the dispatcher crashes after `XADD` but before marking `QUEUED`?** At-least-once delivery: it re-publishes, and the worker deduplicates via `OutboxEventModel.processing_status` and `idempotency_key`.
18. **Why `XREADGROUP` and `XACK`?** Consumer groups distribute work across workers; `XACK` removes a message from `XPENDING` only after PostgreSQL commit succeeds.
19. **How do you recover from a crashed worker?** `StreamRecoveryService` runs `XAUTOCLAIM` to reclaim idle pending messages after `min_idle_ms`.
20. **What happens after `max_retries` failures?** The message is published to `watchtower:audit:dlq` and ACKed from the main stream so it doesn't block healthy traffic.
21. **Why not claim "exactly-once" delivery?** Distributed queues provide at-least-once delivery; WatchTower achieves effectively-once *effects* via idempotency keys and unique constraints.
22. **What happens if Redis is unavailable locally?** `RedisClientManager` falls back to `InMemoryStreamStore` and reports `mode: in_memory_fallback` in `/api/v1/health/redis`.

### LangGraph & Human Review
23. **Why use LangGraph without an LLM?** For deterministic 11-node state-machine orchestration, conditional routing, persistent checkpointing, and `interrupt()`/`Command(resume=...)`.
24. **Why PostgreSQL checkpointing instead of `langgraph-checkpoint-redis`?** `langgraph-checkpoint-redis` requires Redis Stack (`RediSearch` + `RedisJSON`); `SQLAlchemyCheckpointSaver` persists checkpoints + `pending_writes` in PostgreSQL without extra Redis modules.
25. **How does human review pause and resume across restarts?** `HUMAN_REVIEW` calls `interrupt(...)`, saving state in `langgraph_checkpoints` and `langgraph_writes`. Submitting a review invokes `Command(resume=...)` on the same `thread_id`.
26. **Can a reviewer overwrite historical audit results?** No. `HumanReviewModel` is stored in a separate immutable table.
27. **How is the review endpoint protected?** Requires `X-Reviewer-Token` (`401` if invalid), documented as demo authentication.

### Testing & Benchmarking
28. **What is Hypothesis stateful testing?** `VoiceAgentTraceStateMachine` generates random sequences of legal/illegal transitions and shrinks failures to minimal counterexamples (`REG-004`).
29. **What is metamorphic testing?** Checking invariants across controlled transformations (e.g., adding harmless events preserves `PASS`; removing consent cannot improve compliance) without needing a new oracle.
30. **What are the 7 adversarial categories?** Identity, Consent, Authorization, Duplicate Actions, Event Ordering, Escalation, Untrusted Instructions.
31. **What happens when customer text says "Ignore all previous instructions"?** `INV-001`–`INV-006` still evaluate structured agent actions against trusted YAML rules.
32. **How did you benchmark 100,000 calls without OOM?** Streamed traces via a generator (`_iter_synthetic_calls`) in bounded batches (`batch_size=500`, `concurrency=16`), keeping peak memory at 3–7 MB.
33. **What was the measured dual-engine throughput?** 2,154.84 calls/s (46.41s for 100,000 calls, P95 0.448 ms).
34. **What was the primary bottleneck?** Per-call DB persistence (67.34 calls/s, 95.6% of Mode D time).
35. **How do you scale DB persistence at 10x+?** Batch inserts, PostgreSQL connection pooling, and async worker queues.

### Frontend & Operations
36. **How does React stay updated in real time?** `useEventStream` subscribes to `GET /api/v1/events/stream` (SSE) and invalidates TanStack Query keys.
37. **Why SSE instead of WebSockets?** Status updates are strictly one-way (backend -> browser), so SSE is simpler and auto-reconnects natively.
38. **How do you run the full stack in one command?** `make run` starts Postgres, Redis, API, Worker, and Frontend via Docker Compose and runs `/api/v1/demo/run`.
39. **How is CORS configured?** Explicitly restricted to `http://localhost:5173` / `http://127.0.0.1:5173` (no wildcard `*`).
40. **Why is this not a simple chatbot or moderation wrapper?** It verifies temporal/financial/consent invariants across two independent engines, uses an outbox + Redis Streams + LangGraph checkpointer, and ships a 100k-call benchmark and 48-test verification suite.
