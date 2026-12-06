# 08 — Codebase Tour

- `src/watchtower/domain/`: Pydantic v2 schemas (`ConversationEvent`, `NormalizedTrace`, `PolicySet`, `Finding`, `AuditResult`) and `StrEnum`s (`EventType`, `ProcessingStatus`, `ReviewDecision`).
- `src/watchtower/ingestion/` & `src/watchtower/normalization/`: `EventIngestor` & `TraceNormalizer` (validation, deduplication, sequence sorting).
- `src/watchtower/policies/`: `default_v1.yaml`, `loader.py`, `validator.py`.
- `src/watchtower/engines/engine_a/` & `engine_b/`: Independent declarative evaluator & sequential state machine.
- `src/watchtower/comparison/`: `DifferentialComparator` & `reporting.py` (precision/recall/F1).
- `src/watchtower/persistence/`: `database.py`, `models.py` (12 tables), `repository.py`.
- `src/watchtower/infrastructure/`: `redis/` (`client.py`, `streams.py`, `producer.py`, `consumer.py`, `recovery.py`, `cache.py`, `metrics.py`) and `sse.py`.
- `src/watchtower/workflow/`: `checkpointer.py`, `state.py`, `graph.py` (11-node LangGraph).
- `src/watchtower/scenario_generator/`: `strategies.py`, `generator.py`, `mutations.py`, `transformations.py`, `labeling.py`, `corpus.py`, `serialization.py`.
- `src/watchtower/benchmark/`: `environment.py`, `runner.py` (100k-call streaming benchmark).
- `src/watchtower/api/` & `src/watchtower/main.py`: FastAPI routes, CORS, SSE, error handlers.
- `src/watchtower/worker.py` & `src/watchtower/cli/`: Background stream worker & CLI (`demo`, `benchmark`, `regressions`).
- `frontend/src/`: React 18 + TypeScript + Vite SPA (`api/`, `hooks/`, `components/`, `pages/`).
- `tests/`: `unit/`, `invariants/`, `property/`, `adversarial/`, `metamorphic/`, `regression/`, `integration/`.
