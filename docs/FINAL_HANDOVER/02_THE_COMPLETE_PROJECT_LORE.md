# 02 — The Complete Project Lore (Phase A to Phase C)

## Why WatchTower Was Built in Three Phases

### Phase A: The Core Differential Verification Foundation
1. **Why two independent engines?** A single checker can have blind spots. Pairing **Engine A** (declarative fact predicates) with **Engine B** (sequential state machine) catches implementation discrepancies.
2. **Why PostgreSQL?** Audit trails, raw events, findings, and disagreements must be durable, queryable, and ACID-transactional.
3. **Why no LLM-as-a-judge?** LLMs are non-deterministic, costly, and cannot guarantee reproducible safety invariants.

### Phase B: Adversarial, Property-Based & Benchmark Rigor
1. **Why adversarial generation?** Handcrafted happy-path tests miss edge cases. WatchTower added 7 attack categories (A–G), 8 controlled mutations, and 8 metamorphic relations.
2. **Why Hypothesis?** Stateful `RuleBasedStateMachine` testing explores arbitrary transition sequences and shrinks failures—which actually uncovered `REG-004` (`RECORDING_STOPPED` without `RECORDING_STARTED`).
3. **Why an independent oracle?** Agreement between Engine A and Engine B does not prove correctness if both share a blind spot (`REG-001`, `REG-002`). `IndependentOracle` measures precision, recall, and F1 separately.
4. **Why 100,000-call benchmarking?** To prove the verification engine scales to 2,154+ calls/s in-memory and identify that per-call DB persistence (67.34 calls/s) is the real bottleneck.

### Phase C: Distributed Reliability, LangGraph & React UI
1. **Why Redis Streams + Transactional Outbox?** Decouples event ingestion from DB-heavy audit execution with at-least-once delivery, `XAUTOCLAIM` recovery, and a Dead-Letter Queue.
2. **Why LangGraph?** Coordinates the 11-node deterministic audit workflow with persistent checkpoints (`langgraph_checkpoints`) so human-in-the-loop reviews (`HUMAN_REVIEW`) survive worker restarts.
3. **Why React + SSE?** Gives engineers and reviewers a live observability UI (`http://localhost:5173`) to inspect timelines, compare engines, resolve disagreements, and run labs.
