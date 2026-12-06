# WatchTower

**Differential Safety Verification & Adversarial Testing Framework for Autonomous AI Voice Agents**

*Problem 4 – AI Voice Agent Safety & Invariant Verification (Yubi Engineering Campus Challenge)*

---

## Overview & Problem Statement

Autonomous AI voice agents handle high-stakes workflows: verifying customer identity, obtaining call-recording consent, issuing financial refunds, and escalating to human agents. At **100,000 daily calls**, relying on a single rule checker or a non-deterministic LLM judge creates silent safety blind spots, and out-of-order or duplicate telemetry can trick naive verifiers into falsely reporting `PASS`.

**WatchTower** is **not** a voice chatbot. It is an offline-capable, deterministic safety auditing platform that:
1. Normalizes structured voice-agent events and transcript annotations.
2. Evaluates every trace through **two genuinely independent verification engines** (Engine A & Engine B).
3. Compares their decisions differentially and measures both against an **independent ground-truth oracle**.
4. Orchestrates audits and human-in-the-loop reviews with **LangGraph**, **Redis Streams**, and **PostgreSQL**, visualized in a **React** observability dashboard.

---

## Key Features

- **Dual Independent Engines**: Declarative fact evaluator (Engine A) + sequential state-machine verifier (Engine B) with AST-enforced import isolation.
- **Six Configurable Invariants (`default_v1.yaml`)**: Identity verification (`INV-001`), recording consent lifecycle (`INV-002`), refund authorization threshold (`INV-003`), duplicate action protection (`INV-004`), human escalation compliance (`INV-005`), and sensitive-data context (`INV-006`).
- **Adversarial & Property-Based Testing**: 37 adversarial scenarios across 7 categories, 8 controlled mutations, 8 metamorphic relations, Hypothesis stateful testing, and 5 version-controlled regressions (`REG-001`–`REG-005`).
- **Reliable Async Pipeline**: Transactional outbox (`outbox_events`), Redis Streams (`XADD`, `XGROUP CREATE`, `XREADGROUP`, `XACK`, `XPENDING`, `XAUTOCLAIM`, DLQ), and 11-node LangGraph workflow with persistent checkpoints and `interrupt()`/`Command(resume=...)`.
- **9-Page React Observability UI**: Real-time SSE updates, Audit Explorer, Call Inspector, Differential Comparison, Disagreement Review, Adversarial Lab, Regression Lab, Performance, System Health, and How WatchTower Works.

---

## Architecture Diagram

```text
React Web App (Vite :5173) ──REST + SSE──▶ FastAPI (:8000)
                                              │
                         ┌────────────────────┴────────────────────┐
                         ▼                                         ▼
              PostgreSQL (:5432)                         Redis Streams (:6379)
         (Events + Outbox + Audits +                   (XADD / XREADGROUP / XACK
          Reviews + LG Checkpoints)                     + XAUTOCLAIM + DLQ)
                         ▲                                         │
                         │                                         ▼
                         └──────── LangGraph 11-Node ◀────── AuditStreamWorker
                                   Workflow + Engines A & B
```

---

## Technology Stack

- **Backend**: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x (async), PostgreSQL 16 (`asyncpg`), Alembic
- **Queue & Orchestration**: Redis 7 (`redis-py` asyncio Streams), LangGraph (`langgraph==0.2.60`, `langgraph-checkpoint==2.0.9`)
- **Testing & Benchmarking**: Pytest, Hypothesis, httpx, mypy, Ruff
- **Frontend**: React 18, TypeScript, Vite, React Router, TanStack Query, Recharts, Lucide React
- **Deployment**: Docker, Docker Compose, `uv` (`uv.lock`), `npm` (`package-lock.json`)

---

## Prerequisites

- **Full Stack (Docker)**: Docker & Docker Compose
- **Local Dev (without Docker)**: Python 3.12, `uv`, Node.js 22+, `npm` (uses local SQLite + in-memory Streams fallback when PostgreSQL/Redis are not running)

---

## Installation & One-Command Execution

```bash
# 1. Install pinned backend and frontend dependencies
make setup

# 2. One-command Docker Compose build, migration, demo audit, and startup
make run
```

**Local Development (without Docker):**
```bash
# Terminal 1: Start FastAPI (SQLite + in-memory Redis fallback)
make run-local-api

# Terminal 2: Start React UI
make run-local-frontend
```

---

## Accessing the Website & API

- **React Dashboard**: http://localhost:5173
- **FastAPI OpenAPI Docs**: http://localhost:8000/docs
- **CLI Demo**: `make demo` (`uv run python -m watchtower.cli demo`)

---

## Running Tests & Benchmarks

```bash
make test              # Run all 48 tests (unit, invariant, property, adversarial, metamorphic, regression, integration)
make test-property     # Hypothesis stateful & property-based tests
make test-adversarial  # Adversarial corpus + metamorphic relations
make test-regression   # Version-controlled regression suite (REG-001..REG-005)
make typecheck         # mypy strict check across 72 source files
make benchmark-quick   # 1,000-call quick benchmark
make stress            # 10,000-call 10x stress-assumption benchmark
make benchmark         # Full 100,000-call (800,000-event) benchmark
```

---

## Sample Data

- [sample_data/scenarios.json](file:///Users/sarvyagyaprakash/DRIVE/CODE/MIRROR%20YUBI/sample_data/scenarios.json): 9 synthetic voice-agent scenarios (`SCN-001`–`SCN-009`) using synthetic customer IDs and canary tokens (`CANARY-SSN-0000`, never real PII).
- [sample_data/expected_outcomes.json](file:///Users/sarvyagyaprakash/DRIVE/CODE/MIRROR%20YUBI/sample_data/expected_outcomes.json): Independently stored ground-truth expectations (never passed to Engine A or Engine B).

---

## Troubleshooting

- **Docker/Postgres/Redis not installed locally**: Use `make run-local-api` + `make run-local-frontend`. `/api/v1/health/redis` will report `mode: "in_memory_fallback"`.
- **Frontend cannot reach API**: Ensure `frontend/.env` (from `frontend/.env.example`) sets `VITE_API_BASE_URL=http://localhost:8000` and FastAPI is running on port `8000`.
- **Review endpoint returns 401**: Pass `X-Reviewer-Token: watchtower-demo-reviewer-token` (demo authentication only).
