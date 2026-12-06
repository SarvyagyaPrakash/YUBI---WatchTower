# WatchTower Interview Preparation

*(Full extended handbook also available in `docs/FINAL_HANDOVER/10_INTERVIEW_PREPARATION.md`.)*

## 30-Second Explanation
"WatchTower is a deterministic, offline-capable safety verification framework for autonomous AI voice agents. It normalizes conversation events, evaluates them through two independent engines—a declarative evaluator and a state-machine verifier—orchestrates human review with LangGraph, decouples ingestion via PostgreSQL's transactional outbox and Redis Streams, and scales to 100,000 daily calls."

## 1-Minute Explanation
"In Problem 4, we audit voice agents at 100,000 calls/day without relying on non-deterministic LLM judges. Single-engine checkers hide blind spots, and out-of-order telemetry can trick naive checkers into false PASSes. WatchTower normalizes events by `sequence_number`, runs Engine A and Engine B independently, measures both against an independent oracle, tests itself with Hypothesis stateful generation and 37 adversarial scenarios, and exposes a 9-page React observability UI."

## 3-Minute Technical Explanation
1. **Ingestion & Normalization**: Pydantic v2 validates UTC timestamps and `call_id` isolation; `TraceNormalizer` deduplicates identical `event_id`s, flags conflicting `event_id`s or `sequence_number`s, and marks compromised traces `is_reliable=False` -> `INDETERMINATE`.
2. **Dual Independent Engines**: Engine A (`TraceFacts` + declarative predicates) and Engine B (`ConversationState` sequential replay) share no evaluation code (verified via AST import tests). Differential comparison caught real bugs (`REG-004`, `REG-005`).
3. **Reliability & Orchestration**: Events and `outbox_events` commit in one PostgreSQL transaction, dispatch to Redis Streams (`XADD`, `XREADGROUP`, `XACK`, `XAUTOCLAIM`, DLQ), and run an 11-node LangGraph workflow with `SQLAlchemyCheckpointSaver` supporting `interrupt()`/`Command(resume=...)` for human review.
4. **Performance**: 100,000 calls (800,000 events) run in 46.41s (2,154.84 calls/s) in-memory; per-call DB commits (67.34 calls/s) are the 10x+ bottleneck.

## 40+ Interview Questions & Answers
See [docs/FINAL_HANDOVER/10_INTERVIEW_PREPARATION.md](file:///Users/sarvyagyaprakash/DRIVE/CODE/MIRROR%20YUBI/docs/FINAL_HANDOVER/10_INTERVIEW_PREPARATION.md) for all 40 questions and answers covering architecture, invariants, concurrency, Redis Streams, transactional outbox, LangGraph checkpointing, Hypothesis, metamorphic testing, and React/SSE.
