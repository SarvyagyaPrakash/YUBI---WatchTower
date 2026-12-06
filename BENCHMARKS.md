# WatchTower Benchmarks

## Test Machine & Dataset
- **Hardware / OS:** `Mac16,13`, 10 CPUs, 16.0 GB RAM, macOS `Darwin 27.2.1`, Python `3.12.13`
- **Host Caveat:** `docker`, `redis-server`, and `psql` are not installed on this machine, so Mode D ran against local async SQLite (`aiosqlite`).
- **Workload:** Streaming synthetic call generator (`seed=20261205`, 8 events/call, 25% refund-limit violations, `batch_size=500`, `concurrency=16`).

## 100,000-Call Run (`uv run python -m watchtower.cli benchmark --calls 100000`)

| Mode | Calls | Events | Wall Time | Calls/s | Avg (ms) | P50 (ms) | P95 (ms) | P99 (ms) | Peak RAM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `A_engine_a_only` | 100,000 | 800,000 | 26.90 s | 3,718.03 | 0.228 | 0.226 | 0.239 | 0.259 | 3.12 MB |
| `B_engine_b_only` | 100,000 | 800,000 | 26.76 s | 3,736.70 | 0.226 | 0.221 | 0.242 | 0.265 | 3.13 MB |
| `C_dual_engines_comparison` | 100,000 | 800,000 | 46.41 s | 2,154.84 | 0.422 | 0.418 | 0.448 | 0.467 | 3.13 MB |
| `D_dual_engines_with_persistence` | 1,000 | 8,000 | 14.85 s | 67.34 | 14.760 | 14.668 | 15.228 | 17.949 | 1.35 MB |
| `E_concurrent_bounded_load` | 100,000 | 800,000 | 55.75 s | 1,793.67 | 0.485 | 0.475 | 0.521 | 0.613 | 6.95 MB |

## What These Numbers Tell Us
- **1x daily average** (`100,000 / 86,400`): **1.1574 calls/s**.
- **10x stress assumption:** **11.574 calls/s** (assumed stress target, not a live production peak).
- **Real bottleneck:** In Mode D, **14,200.02 ms out of 14,849.7 ms (95.6%)** went to per-call database commits. The verification engines themselves take ~0.42 ms combined. Scaling well beyond 67 calls/s requires batching DB writes and pooling PostgreSQL connections.
