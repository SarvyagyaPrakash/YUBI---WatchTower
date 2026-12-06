# WatchTower Quality Audit Report (Initial)

- **Audit Date**: 2026-12-06
- **Scope**: Functionality, Integrations, Security, Performance, Frontend, Assignment Compliance, and Code Quality across Phases A, B, and C.

---

## Tests & Checks Executed During Audit

1. `uv run pytest -v`: 48 passed, 0 failed (using `aiosqlite` and `InMemoryStreamStore` fallback).
2. `uv run mypy src`: 0 errors across 72 source files.
3. `uv run ruff check src tests`: **144 errors** (2 unused imports, 142 `E501` line-length violations).
4. `cd frontend && npm run build`: `tsc -b && vite build` passed (0 errors).
5. Manual code inspection of API routes, persistence, Redis/outbox wiring, LangGraph workflow, and React pages.

---

## Issues Discovered

### 1. [HIGH] Database Health Endpoint Exposes Raw Exception Strings
- **Area**: Security
- **File**: `src/watchtower/api/routes/phase_c.py` (lines 486–492)
- **Evidence**: `except Exception as exc: return {"status": "error", "connected": False, "detail": str(exc)}`. Raw SQLAlchemy exceptions can include database hostnames, ports, or connection credentials.
- **Recommended Fix**: Log the error internally via structured logger and return a sanitized error message (`"Database health check failed."`).

### 2. [HIGH] `POST /api/v1/calls/{call_id}/events` Bypasses Transactional Outbox
- **Area**: Integrations / Reliability
- **File**: `src/watchtower/api/routes/audits.py` (line 61)
- **Evidence**: `ingest_call_events` calls `repo.append_events(...)` instead of `repo.append_events_with_outbox(...)`, so HTTP-ingested events do not create `outbox_events` rows for Redis Streams dispatch.
- **Recommended Fix**: Use `repo.append_events_with_outbox(...)` and dispatch pending outbox messages when `enqueue` is enabled.

### 3. [HIGH] Overview Time-Range Selector Is a UI Placebo
- **Area**: Frontend / Functionality
- **Files**: `frontend/src/pages/Overview.tsx` (lines 17, 25), `frontend/src/api/endpoints.ts`, `src/watchtower/api/routes/phase_c.py` (line 50)
- **Evidence**: `Overview.tsx` includes `range` in `queryKey`, but `watchtowerApi.getDashboardSummary` sends no `range` query parameter and `/api/v1/dashboard/summary` ignores time ranges.
- **Recommended Fix**: Support `?range=1h|24h|7d` in `/api/v1/dashboard/summary` and pass `range` from the frontend.

### 4. [HIGH] Live PostgreSQL, Live Redis, and Docker Compose Unverified on Host
- **Area**: Integrations / Deployment
- **Evidence**: `docker`, `redis-server`, and `psql` are not installed on this macOS host (`command not found`). All integration tests ran against `aiosqlite` and `InMemoryStreamStore`.
- **Recommended Fix**: Clearly mark container/live-PostgreSQL/live-Redis execution as **unverified on this host** (cannot be fabricated).

### 5. [MEDIUM] Overview Dashboard Missing Violations-by-Policy and Agreement-vs-Disagreement Charts
- **Area**: Frontend / Assignment Compliance
- **Files**: `frontend/src/pages/Overview.tsx`, `src/watchtower/api/routes/phase_c.py`
- **Evidence**: Section 8 requests charts for violations by category and engine agreement vs. disagreement; `Overview.tsx` only renders Outcomes and Latency.
- **Recommended Fix**: Compute `violations_by_policy` and `agreement_vs_disagreement` in `/api/v1/dashboard/summary` and render both charts.

### 6. [MEDIUM] `AdversarialLab.tsx` Silent Error Handling on Mutations
- **Area**: Frontend
- **File**: `frontend/src/pages/AdversarialLab.tsx`
- **Evidence**: `genMut` and `runMut` do not display error feedback if the backend returns an HTTP error.
- **Recommended Fix**: Render mutation error states in `AdversarialLab.tsx`.

### 7. [MEDIUM] 144 Ruff Lint Violations Across `src/` and `tests/`
- **Area**: Code Quality
- **Files**: `src/watchtower/api/routes/phase_c.py` (unused `desc`, `AuditRunModel`), plus `E501` line lengths across multiple files.
- **Recommended Fix**: Remove unused imports and clean up formatting (`ruff check` -> 0 errors).

### 8. [MEDIUM] Live FastAPI + Vite Runtime & CORS/SSE Not Yet Smoke-Tested Together
- **Area**: Integrations / Frontend
- **Evidence**: Backend and frontend were tested separately (`AsyncClient` and `vite build`), not over live HTTP/SSE between running processes.
- **Recommended Fix**: Start `uvicorn` locally, run live `curl` / HTTP checks including CORS preflight and `/api/v1/events/stream`, and verify response codes.
