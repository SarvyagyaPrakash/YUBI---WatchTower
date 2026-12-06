# 12 — Final 8–10 Minute Demo Script

- **Minute 0–1 (Problem & Pitch)**: Explain Problem 4 (auditing 100,000 daily voice-agent calls) and open `How WatchTower Works` (`/how-it-works`).
- **Minute 1–2 (Architecture)**: Walk through PostgreSQL + Transactional Outbox + Redis Streams + LangGraph + Engine A/B + React.
- **Minute 2–3 (Safe & Unsafe Calls)**: Open `Overview` (`/`), click **Load Synthetic Demo**, show KPI cards and charts updating via real API data.
- **Minute 3–4 (Call Inspector)**: Open `Audit Explorer` (`/audits`), click `call-synth-001-safe` (all `PASS`), then click `call-synth-002-no-id` to show Engine A & B both flagging `INV-001` & `INV-006` with the violating event highlighted.
- **Minute 4–5 (Differential Comparison)**: Open `Differential Compare` (`/comparisons`), show 1.00 precision/recall/F1 against `IndependentOracle`.
- **Minute 5–6 (Adversarial & Regression Labs)**: Open `Adversarial Lab` (`/adversarial`) -> click **Run Adversarial Job**; open `Regression Lab` (`/regressions`) -> show `REG-004` (Hypothesis counterexample) & `REG-005` (re-escalation fix) -> click **Execute Regression Suite** (5/5 passing).
- **Minute 6–7 (Redis, LangGraph & Health)**: Open `System Health` (`/health`) to show DB, Redis Streams, pending count, and DLQ; mention `Disagreement Review` (`/reviews`) pausing/resuming LangGraph.
- **Minute 7–8 (Performance)**: Open `Performance` (`/performance`) -> click **Run Quick Benchmark** and cite the 100,000-call benchmark (2,154.84 calls/s dual-engine, 67.34 calls/s DB persistence).
- **Minute 8–10 (Limitations & Q&A)**: Cover annotation dependency, demo auth, and DB batching at 10x scale.
