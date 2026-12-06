# 07 — React Website User Guide

## Starting the Application
- **With Docker Compose**: `make run` (starts PostgreSQL, Redis, FastAPI, Worker, Frontend, and loads demo data).
- **Local Dev (without Docker)**:
  - Terminal 1 (Backend): `make run-local-api`
  - Terminal 2 (Frontend): `make run-local-frontend`
- **URLs**: Frontend `http://localhost:5173` | Backend API Docs `http://localhost:8000/docs`

## Page-by-Page Guide
1. **Overview (`/`)**: Click **Load Synthetic Demo** -> calls `POST /api/v1/demo/run` -> populates KPI cards, outcome pie chart, latency bar chart, and recent activity table.
2. **Audit Explorer (`/audits`)**: Filter by status/severity or search `call_id`; click any row to open Call Inspector.
3. **Call Inspector (`/calls/:callId`)**: Shows Engine A and Engine B findings side-by-side and the sequence-ordered event timeline with violating events highlighted in red.
4. **Differential Comparison (`/comparisons`)**: Displays Precision, Recall, F1, FPR, FNR, and Engine A/B accuracy against `IndependentOracle`.
5. **Disagreement Review (`/reviews`)**: Select an unresolved disagreement, keep/enter `X-Reviewer-Token` (`watchtower-demo-reviewer-token`), choose a decision, write an explanation, and click **Submit Review** (persists `HumanReviewModel` & resumes LangGraph).
6. **Adversarial Lab (`/adversarial`)**: Inspect 37 adversarial scenarios; click **Run Adversarial Job** to start an async background job and poll `GET /api/v1/jobs/{job_id}`.
7. **Regression Lab (`/regressions`)**: Click any `REG-001`–`REG-005` row to inspect its trace; click **Execute Regression Suite** (`POST /api/v1/regressions/run`).
8. **Performance (`/performance`)**: Click **Run Quick Benchmark (500 calls)** (`POST /api/v1/benchmarks/run`) to view throughput and P50/P95/P99 latency charts.
9. **System Health (`/health`)**: Live PostgreSQL, Redis mode (`redis` or `in_memory_fallback`), stream backlog, pending messages, and DLQ count.
10. **How WatchTower Works (`/how-it-works`)**: Beginner-friendly A–L architecture walkthrough.
