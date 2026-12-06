# Final Submission Checklist

## Completed
- [x] Phase A, B, and C backend implemented (`src/watchtower/`) with Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic.
- [x] Two independent verification engines (`engine_a`, `engine_b`) with AST isolation tests and 6 configurable invariants (`INV-001`–`INV-006`).
- [x] Adversarial generator (7 categories, 37 scenarios), 8 mutations, 8 metamorphic relations, Hypothesis stateful tests, `IndependentOracle`, and 5 regression cases (`REG-001`–`REG-005`).
- [x] Redis Streams + transactional outbox + DLQ + `XAUTOCLAIM` recovery (plus local `InMemoryStreamStore` fallback).
- [x] 11-node LangGraph workflow with persistent `SQLAlchemyCheckpointSaver` and `HUMAN_REVIEW` interrupt/resume.
- [x] React + TypeScript + Vite 9-page UI (`frontend/`) built cleanly (`npm run build`).
- [x] All 48 pytest tests pass (`7.02s`), `mypy src` passes (`0` errors across 72 files), live `uvicorn` HTTP + CORS smoke test passed.
- [x] 100,000-call benchmark executed and actual numbers recorded in `BENCHMARKS.md` and `SUBMISSION.md`.
- [x] `SUBMISSION.md` verified under 800 words (`wc -w` check).
- [x] `README.md`, `ARCHITECTURE.md`, `TESTING.md`, `BENCHMARKS.md`, `AI_ASSISTANCE_LOG.md`, `docs/REVIEWER_GUIDE.md`, `docs/DEMO_SCRIPT.md`, `docs/INTERVIEW_PREPARATION.md`, and `docs/FINAL_HANDOVER/` created.

## Requires Your Personal Information
- [ ] Replace `[PLACEHOLDER]` for **Candidate Name** in `SUBMISSION.md`.
- [ ] Replace `[PLACEHOLDER]` for **Institution & Roll Identifier** in `SUBMISSION.md`.

## Requires GitHub Publication
- [ ] Initialize/commit to your GitHub repository (if not already committed) and push.
- [ ] Replace `[PLACEHOLDER]` for **GitHub Repository Link** and **Target Commit Hash** in `SUBMISSION.md`.

## Requires Final Manual Verification
- [ ] Run `make run` on a machine with Docker Desktop / Docker Engine installed to verify PostgreSQL 16 + Redis 7.4 + API + Worker + Frontend containers end-to-end.
- [ ] Open `http://localhost:5173` in your browser and walk through `docs/DEMO_SCRIPT.md` once before your interview/demo.

## Not Completed / Known Limitations
- **Live Docker/PostgreSQL/Redis execution on this host**: `docker`, `redis-server`, and `psql` are not installed on this macOS host; integration tests and Mode D benchmarks ran against `aiosqlite` and `InMemoryStreamStore`.
- **Ruff line-length style (`E501`)**: Unused imports were removed, but `E501` (>100 char) line-length items remain in `ruff check`.
- **Demo authentication**: `X-Reviewer-Token` is static demo auth, not enterprise OIDC/RBAC.
