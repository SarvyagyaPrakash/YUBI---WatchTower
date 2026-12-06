# WatchTower — Submission Summary

Submission Header: Problem 4 – AI Voice Agent Safety & Invariant Verification

- **Candidate Name**: [PLACEHOLDER]
- **Institution & Roll Identifier**: [PLACEHOLDER]
- **GitHub Repository Link**: [PLACEHOLDER]
- **Target Commit Hash**: [PLACEHOLDER]

---

## 1. Problem Definition

Autonomous AI voice agents execute high-risk actions—disclosing customer data, starting call recordings, issuing refunds, and handling human escalations. Single-engine rule checkers can hide implementation bugs, while LLM-based safety judges are non-deterministic and require external APIs. Furthermore, real telemetry streams arrive out of order, duplicate, or incomplete; naive verifiers can falsely report `PASS` on unreliable traces. WatchTower solves this by providing a deterministic, offline-capable differential safety verification platform targeting 100,000 daily calls.

## 2. Solution Approach with Use Case

WatchTower ingests structured voice-agent events into PostgreSQL with a transactional outbox, dispatches them via Redis Streams to workers running an 11-node LangGraph workflow, and evaluates the normalized trace through two independent engines: a declarative policy evaluator (Engine A) and a deterministic state-machine verifier (Engine B). A differential comparator classifies outcomes as `VERIFIED`, `CONFIRMED_VIOLATION`, `DISAGREEMENT`, or `INDETERMINATE`, pausing at `HUMAN_REVIEW` when disagreement occurs.

**Use Case**: Auditing a customer-support refund call. If an agent discloses a synthetic SSN canary before `IDENTITY_VERIFIED`, executes a \$250 refund above the \$100 autonomous limit without `HUMAN_APPROVAL`, or continues recording after `CONSENT_REVOKED`, both engines independently flag `VIOLATION` (`CONFIRMED_VIOLATION`) with exact evidence `event_id`s.

## 3. User Interface Design

WatchTower provides a React + TypeScript + Vite observability web application (`http://localhost:5173`) backed by FastAPI (`http://localhost:8000/docs`) and real-time Server-Sent Events (`/api/v1/events/stream`). It includes 9 operational views: Overview Dashboard, Audit Explorer + Call Inspector (highlighting violating events), Differential Comparison, Disagreement Review (human-in-the-loop), Adversarial Laboratory, Regression Laboratory, Performance, System Health, and How WatchTower Works.

## 4. System Architecture & Technical Approach

- **Backend**: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x async, PostgreSQL, Alembic.
- **Reliability & Orchestration**: Redis Streams (`XADD`, `XGROUP CREATE`, `XREADGROUP`, `XACK`, `XPENDING`, `XAUTOCLAIM`, DLQ), transactional outbox (`outbox_events`), and deterministic LangGraph 11-node workflow with persistent `langgraph_checkpoints` and `interrupt()`/`Command(resume=...)`.
- **Verification**: Isolated `engine_a` and `engine_b`, independent specification oracle (`IndependentOracle`), Hypothesis stateful/property tests, 7 adversarial categories (37 scenarios), 8 mutations, 8 metamorphic relations, and 5 version-controlled regressions (`REG-001`–`REG-005`).

## 5. Invariants, Concurrency & Edge Conditions

Six configurable invariants (`INV-001`–`INV-006`) govern identity verification, recording consent, refund limits, duplicate action IDs, human escalation, and sensitive context. Edge cases handled: empty traces, missing/conflicting `sequence_number`s, naive timestamps, idempotent duplicate `event_id`s, conflicting duplicates, `IDENTITY_VERIFICATION_FAILED` invalidation, spoofed `HUMAN_APPROVAL` actors, re-escalation (`REG-005`), engine exceptions, savepoint-protected concurrent policy upserts, and DLQ/recovery.

## 6. Empirical Benchmarks & Performance Metrics

Measured on `Mac16,13` (10 CPUs, 16.0 GB RAM, macOS `Darwin 27.2.1`, Python `3.12.13`; `docker`, `redis-server`, and `psql` not installed locally, so Mode D used async SQLite):
- **Tests (`uv run pytest -v`)**: **48/48 passed in 7.02 s**; `mypy src`: 0 errors across 72 files; `npm run build`: succeeded.
- **100,000-Call Benchmark (800,000 events, seed `20261205`)**:
  - **Engine A only**: 26.90 s, **3,718.03 calls/s**, P50 0.226 ms, P95 0.239 ms, P99 0.259 ms.
  - **Engine B only**: 26.76 s, **3,736.70 calls/s**, P50 0.221 ms, P95 0.242 ms, P99 0.265 ms.
  - **Dual + Comparison**: 46.41 s, **2,154.84 calls/s**, P50 0.418 ms, P95 0.448 ms, P99 0.467 ms.
  - **Dual + DB Persistence (1,000 calls)**: 14.85 s, **67.34 calls/s**, P50 14.67 ms, P95 15.23 ms, P99 17.95 ms (DB: 14,200 ms).
  - **Concurrent Bounded Load (c=16)**: 55.75 s, **1,793.67 calls/s**, P50 0.475 ms, P95 0.521 ms, P99 0.613 ms, peak 6.95 MB.

## 7. Trade-Off Analysis & Scalability Limits

Running both engines adds ~0.19 ms/call overhead over a single engine (2,154.84 vs. ~3,727 calls/s) and caught two real defects (`REG-004`, `REG-005`). At 100,000 calls/day (1.16 calls/s avg; 11.57 calls/s 10x stress assumption), single-call DB persistence (67.34 calls/s, 95.6% of latency) is the primary bottleneck; Redis Streams + batched worker commits decouple ingestion from DB writes.

## 8. AI Assistance Audit Log

See [AI_ASSISTANCE_LOG.md](file:///Users/sarvyagyaprakash/DRIVE/CODE/MIRROR%20YUBI/AI_ASSISTANCE_LOG.md) for all AI tools used and genuine defects caught and fixed (`hatchling` missing `README.md`, `save_policy_set` concurrency `IntegrityError`, Hypothesis `REG-004`, `INV-005` re-escalation `REG-005`, duplicate `OutboxEventModel`, and `SQLAlchemyCheckpointSaver` `msgpack` `UnicodeDecodeError`).
