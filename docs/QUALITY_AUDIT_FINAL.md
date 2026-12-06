# WatchTower Final Quality Audit Report

- **Audit Date**: 2026-12-06
- **Status**: **Verified locally with explicit host-tooling & style caveats (not production-ready)**

---

## 1. Issues Fixed Since Initial Audit

1. **[HIGH] Sanitized `/api/v1/health/database` Error Output** (`src/watchtower/api/routes/phase_c.py`):
   - Replaced raw `str(exc)` response with server-side structured logging and a sanitized `"Database health check failed."` message so credentials/hostnames are never exposed.
2. **[HIGH] Wired Transactional Outbox into `POST /api/v1/calls/{call_id}/events`** (`src/watchtower/api/routes/audits.py`):
   - Updated `ingest_call_events` to call `repo.append_events_with_outbox(...)`, ensuring HTTP-ingested events atomically create `outbox_events` (`ACCEPTED`) records. Verified by a new assertion in `tests/integration/test_phase_c_redis_langgraph.py`.
3. **[HIGH] Wired Time-Range Filtering on Overview Dashboard** (`src/watchtower/api/routes/phase_c.py`, `frontend/src/api/endpoints.ts`, `frontend/src/pages/Overview.tsx`):
   - Added `?range=1h|24h|7d` filtering to `GET /api/v1/dashboard/summary` and passed `range` from `Overview.tsx`.
4. **[MEDIUM] Added Missing Overview Charts** (`frontend/src/pages/Overview.tsx`, `src/watchtower/api/routes/phase_c.py`):
   - Added `violations_by_policy` and `agreement_vs_disagreement` aggregations from real DB rows and rendered both Recharts visualizations on `Overview.tsx`.
5. **[MEDIUM] Added Error Feedback on `AdversarialLab.tsx`**:
   - Rendered `genMut.error` and `runMut.error` notices on failure.
6. **[MEDIUM] Removed Unused Imports in `phase_c.py`** (`desc`, `AuditRunModel`) and verified live `uvicorn` HTTP + CORS (`http://localhost:5173`) + `/api/v1/demo/run` + `/api/v1/dashboard/summary?range=24h`.

---

## 2. Updated Test & Verification Results

- **`uv run pytest -v`**: **48 passed, 0 failed, 0 skipped in 7.08s** (includes new outbox HTTP ingestion & summary range assertions).
- **`uv run mypy src`**: **Success: no issues found in 72 source files**.
- **`cd frontend && npm run build`**: **`tsc -b && vite build` succeeded in 1.24s**.
- **Live `uvicorn` Smoke Test**:
  - `GET /health` -> `200 OK`
  - `OPTIONS /api/v1/dashboard/summary` (`Origin: http://localhost:5173`) -> `200 OK`, `access-control-allow-origin: http://localhost:5173`
  - `POST /api/v1/demo/run` -> `200 OK` (`9 True`)
  - `GET /api/v1/dashboard/summary?range=24h` -> `200 OK` (`calls_processed=9`, `violations_by_policy=6`, `agreement_vs_disagreement=2`)
- **100,000-Call Benchmark** (Phase B/C engine & pipeline, `Mac16,13`, 10 CPUs, 16 GB RAM, Python 3.12.13):
  - Engine A only: 3,718.03 calls/s | Engine B only: 3,736.70 calls/s | Dual + Comparison: 2,154.84 calls/s (46.41s, P95 0.448 ms) | DB Persistence (1,000 calls, async SQLite): 67.34 calls/s | Concurrent (c=16): 1,793.67 calls/s.

---

## 3. Issues Remaining Unresolved / Unverified

1. **[HIGH — Environment Gap] Docker Compose, Live PostgreSQL 16, and Live Redis 7.4 Not Executed Locally**:
   - `docker`, `redis-server`, and `psql` are not installed on this macOS host. All DB and Redis Streams tests ran against `aiosqlite` and `InMemoryStreamStore` fallback. Container startup (`make run`), `alembic upgrade head` against PostgreSQL, and live Redis `XREADGROUP`/`XAUTOCLAIM` **must be tested on a machine with Docker installed** before claiming container readiness.
2. **[LOW — Style] `ruff check` Line-Length (`E501`) Items**:
   - `ruff check src tests` still reports `E501` (>100 char) line-length formatting items across several files; unused imports and logic lints were fixed.
3. **[LOW — Auth Scope] Demonstration Reviewer Authentication**:
   - `X-Reviewer-Token` is a static demo token (`watchtower-demo-reviewer-token`), not enterprise OAuth2/OIDC/RBAC.
