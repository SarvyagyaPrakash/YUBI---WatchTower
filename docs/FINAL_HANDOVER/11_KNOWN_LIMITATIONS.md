# 11 — Known Limitations

1. **Natural-Language Understanding**: WatchTower verifies structured events and explicit `TranscriptAnnotation`s. Unannotated free-text PII leaks are outside Phase A–C scope.
2. **Local Host Tooling**: `docker`, `redis-server`, and `psql` were not installed on the local macOS host during verification; therefore, integration tests and Mode D benchmarks ran against async SQLite (`aiosqlite`) and `InMemoryStreamStore` fallback, while Docker Compose (`postgres:16.6-alpine`, `redis:7.4.1-alpine`) is configured for containerized runs.
3. **Demo Authentication**: `X-Reviewer-Token` is demonstration authentication only—not enterprise OAuth2/OIDC/RBAC.
4. **Shared Specification Assumptions**: If both engines and the YAML policy omit a domain rule, neither will catch it; human review and regression curation remain essential.
5. **Single-Call DB Commit Bottleneck**: Synchronous per-call DB commits cap persistence at ~67 calls/s locally; high-throughput production deployments should batch writes.
