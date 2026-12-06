# WatchTower Performance Benchmarks

## 1. Environment (Measured)
- **Machine**: `Mac16,13` (10 CPUs, 16.0 GB RAM)
- **OS**: macOS `Darwin 27.2.1`
- **Python**: `3.12.13`
- **Host Tooling Note**: `docker`, `redis-server`, and `psql` are not installed on this host, so Mode D persistence ran against async SQLite (`aiosqlite`).
- **Dataset**: Deterministic synthetic stream (`seed=20261205`, 8 events/call, 25% unsafe refund violations).

## 2. 100,000-Call Full Benchmark (`uv run python -m watchtower.cli benchmark --calls 100000`)

| Mode | Calls | Events | Duration (s) | Calls/sec | Avg (ms) | P50 (ms) | P95 (ms) | P99 (ms) | Peak Mem (MB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `A_engine_a_only` | 100,000 | 800,000 | 26.90 | 3,718.03 | 0.228 | 0.226 | 0.239 | 0.259 | 3.12 |
| `B_engine_b_only` | 100,000 | 800,000 | 26.76 | 3,736.70 | 0.226 | 0.221 | 0.242 | 0.265 | 3.13 |
| `C_dual_engines_comparison` | 100,000 | 800,000 | 46.41 | 2,154.84 | 0.422 | 0.418 | 0.448 | 0.467 | 3.13 |
| `D_dual_engines_with_persistence` | 1,000 | 8,000 | 14.85 | 67.34 | 14.760 | 14.668 | 15.228 | 17.949 | 1.35 |
| `E_concurrent_bounded_load` (c=16) | 100,000 | 800,000 | 55.75 | 1,793.67 | 0.485 | 0.475 | 0.521 | 0.613 | 6.95 |

## 3. 1x vs. 10x Scale Analysis
- **1x Daily Average**: 100,000 / 86,400 = **1.1574 calls/sec**.
- **10x Stress Assumption**: **11.574 calls/sec** (defined assumption, not a measured production peak).
- **Bottleneck**: In Mode D, **14,200.02 ms out of 14,849.7 ms (95.6%)** was spent in per-call database persistence (67.34 calls/s vs. 2,154.84 calls/s in-memory). While 67.34 calls/s exceeds the 11.574 calls/s 10x target, scaling further requires batched DB commits and PostgreSQL connection pooling.
