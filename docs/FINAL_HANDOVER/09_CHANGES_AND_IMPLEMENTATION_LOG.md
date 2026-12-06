# 09 — Changes and Implementation Log (Phase C)

## Modified Files
- `pyproject.toml`, `uv.lock`: Added pinned `redis==5.2.1`, `langgraph==0.2.60`, `langgraph-checkpoint==2.0.9`.
- `src/watchtower/engines/engine_a/evaluator.py`: Fixed `REG-005` (`_eval_escalation` now checks `last_esc > last_clearance` per protected event).
- `src/watchtower/config.py`, `.env.example`: Added `redis_url`, `cors_origins`, `demo_reviewer_token`, `demo_reviewer_id`.
- `src/watchtower/domain/enums.py`: Added `ProcessingStatus` and `ReviewDecision`.
- `src/watchtower/persistence/models.py`, `repository.py`: Added `OutboxEventModel`, `HumanReviewModel`, `AsyncJobModel`, `LangGraphCheckpointModel`, `LangGraphWriteModel`, and outbox/review/job repository methods.
- `src/watchtower/main.py`: Wired `RedisClientManager`, `RedisStreamManager`, `SseEventBus`, `WatchTowerAuditWorkflow`, `CORSMiddleware`, and `phase_c_router`.
- `docker-compose.yml`, `Makefile`, `README.md`, `SUBMISSION.md`, `AI_ASSISTANCE_LOG.md`: Added Redis, Worker, Frontend services, Phase C targets, and updated docs.

## Newly Created Files
- `migrations/versions/0002_phase_c_outbox_reviews_jobs.py`: Alembic migration for Phase C tables.
- `src/watchtower/infrastructure/redis/` (`client.py`, `streams.py`, `producer.py`, `consumer.py`, `recovery.py`, `cache.py`, `metrics.py`) and `src/watchtower/infrastructure/sse.py`.
- `src/watchtower/workflow/` (`checkpointer.py`, `state.py`, `graph.py`) and `src/watchtower/worker.py`.
- `src/watchtower/api/routes/phase_c.py`.
- `frontend/` (complete React + TypeScript + Vite SPA with `package-lock.json`, `Dockerfile`, 10 page components, SSE hook, TanStack Query client).
- `tests/integration/test_phase_c_redis_langgraph.py` and `tests/regression/cases/REG-005_re_escalation_without_new_clearance.json`.
- `docs/FINAL_HANDOVER/01_*.md` through `12_*.md`.
