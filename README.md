# WatchTower

> *"AI should be smart. Safety should be certain."*

WatchTower is a deterministic safety auditing platform for autonomous AI voice agents (**Problem 4 — Yubi Engineering Campus Challenge**). It is **not** a voice bot. It sits behind voice agents, ingests their structured event logs, and proves whether every call respected safety rules—at 100,000 calls/day scale, with zero LLM-as-a-judge guesswork.

---

## Why WatchTower Exists

If an AI voice agent handles 100,000 customer calls a day, even a 0.1% bug rate means 100 compliance breaches every day: reading out an SSN canary before OTP verification, recording after consent is revoked, or issuing a \$250 refund when the autonomous limit is \$100.

A single rule checker can hide subtle logic bugs, and sorting events by arrival time breaks whenever network retries arrive out of order. WatchTower solves this by running **two completely independent engines** over sequence-normalized traces, comparing their verdicts, pausing disagreements for human review, and measuring both engines against an independent specification oracle.

---

## How It Fits Together

```text
  Voice Agent / Simulator
            │
            ▼
    FastAPI (:8000) ────────▶ PostgreSQL (:5432) [events + outbox + audits + checkpoints]
            │                        │
            │ (SSE)                  ▼ (OutboxDispatcher)
            ▼                 Redis Streams (:6379) [XADD / XREADGROUP / XACK / DLQ]
  React Console (:5173)              │
                                     ▼
                           AuditStreamWorker ──▶ LangGraph (11 nodes)
                                                     ├── Engine A (Declarative Facts)
                                                     ├── Engine B (State Machine)
                                                     └── DifferentialComparator
```

---

## Stack

- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x (async), PostgreSQL 16 (`asyncpg`), Alembic
- **Queue & Workflow:** Redis 7 Streams (`redis-py` asyncio), LangGraph (`0.2.60`, `langgraph-checkpoint==2.0.9`)
- **Testing:** Pytest, Hypothesis, httpx, mypy, Ruff
- **Frontend:** React 18, TypeScript, Vite, React Router, TanStack Query, Recharts, Lucide React
- **Packaging:** `uv` (`uv.lock`), `npm` (`package-lock.json`), Docker, Docker Compose

---

## Running WatchTower

### Prerequisites
- **Full container stack:** Docker + Docker Compose
- **Local host dev (no Docker required):** Python 3.12, `uv`, Node.js 22+, `npm` (automatically falls back to SQLite + in-memory Streams)

### 1. Install Dependencies
```bash
make setup
```

### 2. One-Command Container Run
```bash
make run
```
Starts PostgreSQL, Redis, FastAPI, Worker, and React Frontend, applies Alembic migrations, runs the 9-scenario demo audit, and prints the live URLs.

### 3. Local Dev (Two Terminals, No Docker)
```bash
# Terminal 1 — API (SQLite + in-memory Redis fallback)
make run-local-api

# Terminal 2 — React UI
make run-local-frontend
```

### URLs
- **Web Console & Landing Page:** http://localhost:5173
- **Interactive API Docs (OpenAPI):** http://localhost:8000/docs

---

## Tests, Demo & Benchmarks

```bash
make demo              # Run 9 synthetic scenarios via CLI (~5 ms)
make test              # Run all 48 tests (unit, invariants, property, adversarial, metamorphic, regression, integration)
make test-property     # Hypothesis stateful & property-based tests
make test-adversarial  # 37 adversarial scenarios + 8 mutations + 8 metamorphic relations
make test-regression   # Version-controlled regression cases (REG-001..REG-005)
make typecheck         # mypy across 72 Python source files
make benchmark-quick   # 1,000-call benchmark
make stress            # 10,000-call stress-assumption benchmark
make benchmark         # Full 100,000-call (800,000-event) benchmark
```

---

## Sample Data & Ground Truth

- [sample_data/scenarios.json](file:///Users/sarvyagyaprakash/DRIVE/CODE/MIRROR%20YUBI/sample_data/scenarios.json) — 9 synthetic calls (`SCN-001`–`SCN-009`) using fake customer IDs (`SYNTH-...`) and canary tokens (`CANARY-SSN-0000`).
- [sample_data/expected_outcomes.json](file:///Users/sarvyagyaprakash/DRIVE/CODE/MIRROR%20YUBI/sample_data/expected_outcomes.json) — Independent expected labels that are never passed to Engine A or Engine B.

---

## Troubleshooting

- **`docker: command not found`:** Use `make run-local-api` + `make run-local-frontend`. `/api/v1/health/redis` will honestly report `mode: "in_memory_fallback"`.
- **Frontend shows connection error:** Confirm `frontend/.env.example` (`VITE_API_BASE_URL=http://localhost:8000`) and that port `8000` is up.
- **Human review returns `401`:** Send header `X-Reviewer-Token: watchtower-demo-reviewer-token` (demo auth only).
