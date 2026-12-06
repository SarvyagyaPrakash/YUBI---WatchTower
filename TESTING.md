# WatchTower Testing Report

## 1. Test Categories
- **Unit Tests (`tests/unit/`)**: Engine A/B AST import isolation, event normalization (empty trace, idempotent duplicates, conflicting duplicates, out-of-order sorting, missing/conflicting sequence numbers, naive timestamps, `call_id` isolation, all 18 `EventType`s), policy validation, comparator disagreement/missing-finding detection, and engine exception isolation.
- **Invariant Tests (`tests/invariants/`)**: All 6 invariants (`INV-001`–`INV-006`) across valid, invalid, and edge cases, plus all 9 simulator scenarios against `sample_data/expected_outcomes.json`.
- **Property-Based & Stateful Tests (`tests/property/`, `tests/unit/test_property_based.py`)**: Hypothesis arrival-order invariance, duplicate idempotency, missing metadata, sequence collisions, untrusted customer text, and `VoiceAgentTraceStateMachine` (`RuleBasedStateMachine`).
- **Adversarial & Mutation Tests (`tests/adversarial/`)**: 37 scenarios across Categories A–G evaluated against `IndependentOracle` (1.00 precision, recall, F1, 0 disagreements) + Controlled Mutations 1–8.
- **Metamorphic Tests (`tests/metamorphic/`)**: Metamorphic Relations 1–8 verified independently on Engine A and Engine B.
- **Regression Suite (`tests/regression/`)**: Version-controlled artifacts `REG-001` through `REG-005` (including Hypothesis counterexample `REG-004` and re-escalation bug `REG-005`).
- **Integration & Concurrency Tests (`tests/integration/`)**: FastAPI lifecycle, concurrent audit requests, simulated DB failure (HTTP 503), call isolation, transactional outbox, Redis Streams + DLQ + `XAUTOCLAIM` recovery, LangGraph `interrupt()`/`Command(resume=...)` across restart, and reviewer auth (`401` vs `200`).

## 2. Execution Commands
```bash
uv run pytest -v
uv run pytest -v tests/property tests/unit/test_property_based.py
uv run pytest -v tests/adversarial tests/metamorphic
uv run pytest -v tests/regression
uv run mypy src
```

## 3. Actual Observed Results
- **`uv run pytest -v`**: **48 passed, 0 failed, 0 skipped in 7.02 s** (executed against `aiosqlite` and `InMemoryStreamStore` fallback because `docker`, `redis-server`, and `psql` are not installed on this host).
- **`uv run mypy src`**: **Success: no issues found in 72 source files**.
- **`cd frontend && npm run build`**: **`tsc -b && vite build` succeeded**.
- **`uv run ruff check src tests`**: Unused imports fixed; `E501` (>100 char) line-length formatting items remain.
