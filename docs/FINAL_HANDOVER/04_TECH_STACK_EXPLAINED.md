# 04 — Tech Stack Explained

| Technology | What It Is | Why WatchTower Uses It | Where It Lives | If Removed |
|---|---|---|---|---|
| **Python 3.12** | Primary backend language | Fast prototyping, strong typing, Hypothesis/LangGraph ecosystem | `src/watchtower/` | Backend ceases to exist |
| **FastAPI** | Async Python web framework | Pydantic v2 validation, OpenAPI docs, SSE streaming | `src/watchtower/main.py`, `api/` | No HTTP/SSE interface |
| **Pydantic v2** | Data validation library | Strict event schemas, UTC timestamp checks, zero `eval()` policies | `src/watchtower/domain/` | Unvalidated dicts, silent bugs |
| **PostgreSQL** | Relational ACID database | Authoritative source of truth for events, audits, outbox, reviews | `src/watchtower/persistence/` | No durable audit trail |
| **SQLAlchemy 2.x** | Async ORM & SQL toolkit | Type-safe async queries, savepoints, migrations | `persistence/models.py`, `repository.py` | Manual raw SQL everywhere |
| **Redis + Streams** | In-memory data store & log | Consumer groups (`XREADGROUP`), `XAUTOCLAIM` recovery, DLQ | `src/watchtower/infrastructure/redis/` | Coupled synchronous processing |
| **Transactional Outbox** | DB + queue atomicity pattern | Prevents lost messages if crash occurs between DB commit & Redis | `OutboxEventModel`, `producer.py` | Dual-write inconsistency |
| **LangGraph** | Stateful workflow graph | Deterministic 11-node orchestration & `interrupt()` human review | `src/watchtower/workflow/` | Ad-hoc control flow without pause/resume |
| **Hypothesis** | Property-based testing | Explores transition sequences & shrinks counterexamples (`REG-004`) | `tests/property/`, `strategies.py` | Only manual test cases |
| **Pytest** | Test runner | Runs 48 unit, invariant, metamorphic, regression & integration tests | `tests/` | No automated verification |
| **React + TypeScript + Vite** | Frontend SPA stack | Type-safe 9-page observability UI with fast HMR | `frontend/` | CLI/API only |
| **TanStack Query + Recharts** | Data fetching & charts | Caching, polling, SSE invalidation, latency/outcome charts | `frontend/src/pages/` | Manual `useEffect` boilerplate |
| **Docker + Compose** | Containerization | One-command reproducible stack (`make run`) | `Dockerfile`, `docker-compose.yml` | Manual local setup |
