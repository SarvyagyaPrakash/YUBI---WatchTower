# WatchTower Reviewer Guide

This guide lets a reviewer run, inspect, and test WatchTower without reading the entire codebase.

---

## 1. Clone and Run

```bash
git clone <YOUR_GITHUB_REPO_URL>
cd "MIRROR YUBI"
```

### Option A: One-Command Docker Compose (Requires Docker)
```bash
make run
```
Expected output: PostgreSQL, Redis, FastAPI, Worker, and Frontend start; `/api/v1/demo/run` executes 9 synthetic scenarios; terminal prints:
`WatchTower is ready: Frontend http://localhost:5173 | API http://localhost:8000/docs`

### Option B: Local Dev Without Docker (Python 3.12 + `uv` + Node.js 22)
```bash
make setup
# Terminal 1 (Backend):
make run-local-api
# Terminal 2 (Frontend):
make run-local-frontend
```

---

## 2. Open the Dashboard & Load Data
1. Open **http://localhost:5173** in your browser.
2. On the **Overview Dashboard**, click **Load Synthetic Demo** (if not already populated by `make run`).
3. **Expected result**: 9 calls processed (`1` `VERIFIED`, `6` `CONFIRMED_VIOLATION`, `2` `INDETERMINATE`), KPI cards and 4 Recharts charts populate from live API responses.

---

## 3. Inspect a Call & Identify a Safety Violation
1. Click **Audit Explorer** in the left sidebar.
2. Click **`call-synth-002-no-id`** (`CONFIRMED_VIOLATION`).
3. **Expected result**:
   - **Engine A** and **Engine B** both show `INV-001: VIOLATION` and `INV-006: VIOLATION`.
   - The **Conversation Event Timeline** highlights event `e2-2` (`SENSITIVE_DATA_DISCLOSED`) in red as violation evidence because `IDENTITY_VERIFIED` never occurred prior to disclosure.

---

## 4. Compare Both Engines
1. Click **Differential Compare** in the left sidebar.
2. **Expected result**: Displays precision (`1.0`), recall (`1.0`), F1 (`1.0`), accuracy (`100.0%`), and agreement (`100.0%`) measured over the 37 adversarial scenarios against `IndependentOracle`.

---

## 5. Run Tests & Benchmarks
```bash
make test              # Expected: 48 passed in ~7s
make demo              # Expected: 9/9 scenarios match expected outcomes in ~5ms
make benchmark-quick   # Expected: JSON report with Modes A-E throughput & P50/P95/P99
make benchmark         # Full 100,000-call benchmark (~2-3 minutes)
```

---

## 6. Common Errors & Solutions
- **`docker: command not found`**: Use Option B (`make run-local-api` + `make run-local-frontend`).
- **401 Unauthorized on Review Submit**: Enter demo token `watchtower-demo-reviewer-token` in the Reviewer Token field on the **Disagreement Review** page.
- **Port 8000 or 5173 already in use**: Stop conflicting processes or run `make stop` if Docker containers are running.
