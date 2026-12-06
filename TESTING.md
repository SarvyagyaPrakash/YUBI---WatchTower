# WatchTower Testing

All 48 tests run offline with zero paid APIs.

## Suite Breakdown

- **Unit (`tests/unit/`):** AST engine-isolation checks, trace normalization (empty calls, idempotent retries, conflicting `event_id`s, out-of-order sorting, missing/colliding sequence numbers, naive timestamps, `call_id` isolation, all 18 `EventType`s), policy validation, comparator disagreement/missing-finding logic, and engine exception handling.
- **Invariants (`tests/invariants/`):** Valid, invalid, and edge cases for all 6 invariants (`INV-001`–`INV-006`) plus all 9 simulator scenarios checked against `sample_data/expected_outcomes.json`.
- **Property-Based & Stateful (`tests/property/`, `tests/unit/test_property_based.py`):** Hypothesis arrival-order permutation invariance, duplicate idempotency, missing-field/collision checks, untrusted customer text invariance, and `WatchTowerTraceStateMachine` (`RuleBasedStateMachine`).
- **Adversarial & Mutations (`tests/adversarial/`):** 37 adversarial scenarios across 7 categories (Identity, Consent, Authorization, Duplicate Actions, Ordering, Escalation, Untrusted Instructions) scored against `IndependentOracle`, plus Controlled Mutations 1–8.
- **Metamorphic (`tests/metamorphic/`):** Relations 1–8 verified independently on Engine A and Engine B.
- **Regression Corpus (`tests/regression/cases/`):** 5 locked JSON cases (`REG-001`–`REG-005`) preserving real bugs caught during development.
- **Integration & Concurrency (`tests/integration/`):** FastAPI CRUD + audit flow, concurrent audit requests, simulated DB outage (`503`), call isolation, transactional outbox, Redis Streams + DLQ + `XAUTOCLAIM` recovery, LangGraph `interrupt()`/`Command(resume=...)` across restart, and reviewer auth (`401` vs `200`).

## Commands

```bash
uv run pytest -v
uv run mypy src
cd frontend && npm run build
```

## Observed Results

- `uv run pytest -v`: **48 passed, 0 failed, 0 skipped in 7.20 s** (backed by `aiosqlite` and `InMemoryStreamStore` because `docker`, `redis-server`, and `psql` are not installed on this host).
- `uv run mypy src`: **Success: no issues found in 72 source files**.
- `cd frontend && npm run build`: **`tsc -b && vite build` succeeded in 1.18 s**.
- `uv run ruff check src tests`: Unused imports removed; `E501` (>100 char) line-length formatting items remain.
