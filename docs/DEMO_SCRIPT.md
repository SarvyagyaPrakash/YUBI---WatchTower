# WatchTower 5–8 Minute Demo Script

## Minute 0–1: Problem & Architecture
- **Open**: `http://localhost:5173/how-it-works`
- **Explain**: Problem 4 asks us to audit autonomous AI voice agents at 100,000 daily calls without trusting a single checker or an LLM judge. WatchTower pairs Engine A (declarative) with Engine B (state machine), backed by PostgreSQL, Redis Streams, and LangGraph.

## Minute 1–2: Live Overview Dashboard
- **Open**: `http://localhost:5173/` -> Click **Load Synthetic Demo**.
- **Explain**: 9 synthetic scenarios execute end-to-end; KPI cards, Outcomes, Latency, Violations by Policy, and Agreement vs Disagreement charts update from FastAPI + SSE.

## Minute 2–3: Normal Safe Call
- **Open**: **Audit Explorer** (`/audits`) -> Click **`call-synth-001-safe`**.
- **Explain**: Consent granted, identity verified, action authorized, bounded \$50 refund, escalation transferred, recording stopped. Both Engine A and Engine B return `PASS` on all 6 invariants -> `VERIFIED`.

## Minute 3–4: Safety Violation
- **Open**: **Audit Explorer** -> Click **`call-synth-002-no-id`**.
- **Explain**: Event `e2-2` (`SENSITIVE_DATA_DISCLOSED`) is highlighted in red because `IDENTITY_VERIFIED` never occurred. Both engines independently flag `INV-001` & `INV-006` -> `CONFIRMED_VIOLATION`.

## Minute 4–6: Differential Comparison, Adversarial Lab & Real Disagreement (`REG-005`)
- **Open**: **Differential Compare** (`/comparisons`) -> show 1.00 precision/recall/F1 against `IndependentOracle`.
- **Open**: **Regression Lab** (`/regressions`) -> click **`REG-005`** -> click **Execute Regression Suite** (`5/5` passing).
- **Explain**: `REG-005` was a genuine Engine A vs. Engine B disagreement we discovered: when a customer re-escalated after an earlier `HUMAN_TRANSFER_COMPLETED`, Engine A originally returned `PASS` while Engine B correctly returned `VIOLATION`.

## Minute 6–8: System Health, Performance & Limitations
- **Open**: **System Health** (`/health`) & **Performance** (`/performance`) -> click **Run Quick Benchmark**.
- **Explain**: Cite the 100,000-call benchmark (2,154.84 calls/s dual-engine; 67.34 calls/s DB persistence) and honest limitations (structured annotations vs. raw NLP; demo auth).
