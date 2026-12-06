Submission Header: Problem 4 – AI Voice Agent Safety & Invariant Verification
Candidate Name: [Sarvyagya Prakash]
Institution & Roll Identifier: [VIT University - 23BAI10759]
GitHub Repository Link: [https://github.com/SarvyagyaPrakash/YUBI---WatchTower.git]
Target Commit Hash: [6dccca200aee9241c77b388d194e8bc70616205b]

---

## 1. Problem Definition

Putting an autonomous AI voice agent on 100,000 calls a day means even a 0.1% failure rate causes 100 daily incidents: leaking account data before OTP verification, recording after consent is withdrawn, or retrying refunds past dollar ceilings. Grading those calls with an LLM is slow and non-deterministic, while single-engine rule scripts break quietly on out-of-order or duplicate telemetry. WatchTower audits those call traces deterministically, offline, and at scale.

## 2. Solution Approach with Use Case

WatchTower acts like a flight data recorder for voice bots:
1. Voice agents (or the local simulator) post structured events (`CALL_STARTED`, `IDENTITY_VERIFIED`, `ACTION_EXECUTED`) to FastAPI.
2. PostgreSQL stores events and a transactional outbox row in one commit; a dispatcher pushes jobs onto Redis Streams (`XADD`).
3. A worker runs an 11-node LangGraph workflow that normalizes the trace by `sequence_number` and passes it to **two isolated checkers**—Engine A (declarative predicates) and Engine B (sequential state machine).
4. A differential comparator classifies results as `VERIFIED`, `CONFIRMED_VIOLATION`, `DISAGREEMENT`, or `INDETERMINATE`, pausing disagreements at `HUMAN_REVIEW`.

**Use case:** If an agent issues a \$250 refund (limit: \$100) without `HUMAN_APPROVAL` or discloses a canary SSN before `IDENTITY_VERIFIED`, both engines independently flag `VIOLATION` with exact evidence `event_id`s.

## 3. User Interface Design

WatchTower ships a React + TypeScript + Vite console (`http://localhost:5173`, paired with OpenAPI at `http://localhost:8000/docs`) styled in an editorial charcoal (`#171E19`) and golden-yellow (`#FFE17C`) palette. It provides a 7-section product overview plus 9 operational views: Overview Dashboard (with live SSE updates and time-range filters), Audit Explorer, Call Inspector (red-highlighting violation events on the timeline), Differential Comparison, Disagreement Review, Adversarial Lab, Regression Lab, Performance, and System Health.

## 4. System Architecture & Technical Approach

- **Storage & Queueing:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x async, PostgreSQL 16 (Alembic), and Redis 7 Streams (`XGROUP CREATE`, `XREADGROUP`, `XACK`, `XPENDING`, `XAUTOCLAIM`, plus `watchtower:audit:dlq`). When `redis-server` or `docker` is absent locally, `InMemoryStreamStore` and `aiosqlite` act as explicit fallbacks.
- **Orchestration:** A deterministic 11-node LangGraph graph persists checkpoints (`langgraph_checkpoints`, `langgraph_writes`) in SQL via `SQLAlchemyCheckpointSaver`, enabling pause/resume across worker restarts without requiring Redis Stack modules.
- **Data Structures:** Engine A builds an immutable `TraceFacts` position index per `EventType`; Engine B mutates a per-call `ConversationState` struct step-by-step. AST import tests enforce zero cross-imports.

## 5. Invariants, Concurrency & Edge Conditions

Six configurable YAML invariants (`INV-001`–`INV-006`) govern identity verification, recording consent lifecycle, autonomous refund ceilings, unique `action_id` execution, escalation hold, and disclosure context. Edge conditions tested include empty calls, missing/colliding `sequence_number`s, naive timestamps, idempotent vs. conflicting `event_id` retries, `IDENTITY_VERIFICATION_FAILED` after prior verification, spoofed `CUSTOMER` approvals, re-escalation (`REG-005`), engine crashes, and concurrent audit persistence (handled via `begin_nested()` savepoints on policy upserts). Database outages return HTTP `503` rather than an unrecorded `PASS`.

## 6. Empirical Benchmarks & Performance Metrics

Measured locally on `Mac16,13` (10 CPUs, 16.0 GB RAM, macOS `Darwin 27.2.1`, Python `3.12.13`; `docker`, `redis-server`, and `psql` were not installed on the host, so persistence used async SQLite):
- **Automated Suite (`uv run pytest -v`):** 48/48 passed in **7.02 s**; `mypy src`: 0 errors across 72 files; `npm run build`: clean. Against `IndependentOracle` on 37 adversarial scenarios, both engines scored **1.00 precision, 1.00 recall, 1.00 F1**.
- **100,000-Call Benchmark (800,000 events, seed `20261205`):**
  - Engine A only: **3,718.03 calls/s** (26.90 s, P50 0.226 ms, P95 0.239 ms, P99 0.259 ms)
  - Engine B only: **3,736.70 calls/s** (26.76 s, P50 0.221 ms, P95 0.242 ms, P99 0.265 ms)
  - Dual + Comparison: **2,154.84 calls/s** (46.41 s, P50 0.418 ms, P95 0.448 ms, P99 0.467 ms)
  - Dual + DB Persistence (1,000 calls): **67.34 calls/s** (14.85 s, P50 14.67 ms, P95 15.23 ms, P99 17.95 ms)
  - Concurrent Bounded Load (c=16): **1,793.67 calls/s** (55.75 s, P95 0.521 ms, peak 6.95 MB)

## 7. Trade-Off Analysis & Scalability Limits

Running two independent checkers cuts raw compute throughput from ~3,727 calls/s to 2,154.84 calls/s (+0.19 ms/call), which is tiny next to DB commit cost (14.2 ms/call) and paid for itself by catching `REG-004` and `REG-005`. At 100,000 calls/day (1.16 calls/s avg; 11.57 calls/s under a 10x stress assumption), single-call synchronous DB transactions (95.6% of Mode D runtime) are the clear bottleneck; scaling past ~67 calls/s requires batched inserts and pooled PostgreSQL connections.

## 8. AI Assistance Audit Log

See [AI_ASSISTANCE_LOG.md](file:///Users/sarvyagyaprakash/DRIVE/CODE/MIRROR%20YUBI/AI_ASSISTANCE_LOG.md) for the full log of AI tools used and seven real defects caught and fixed—including the `save_policy_set` concurrency `IntegrityError`, Hypothesis-shrunk `REG-004`, Engine A's re-escalation false negative `REG-005`, and `SQLAlchemyCheckpointSaver`'s `msgpack` `UnicodeDecodeError`.
