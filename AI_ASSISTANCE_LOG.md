# AI Assistance Log

## Tools and Models Used
- **Assistant**: Antigravity (Gemini-based coding agent)
- **Role**: Architecture scaffolding, Pydantic/SQLAlchemy/FastAPI implementation, test authoring, and documentation.
- **Verification**: Every generated module was verified locally via `uv`, `python -m watchtower.cli demo`, `pytest`, `ruff`, and `mypy`.

---

## Real Defects, Failed Checks, and Corrections

### 1. Package Build Failure (`hatchling` missing `README.md`)
- **Context**: Initial `uv lock && uv sync` execution after creating `pyproject.toml`.
- **Failure**: `hatchling.build.build_editable` exited with code 1 (`OSError: Readme file does not exist: README.md`) because `pyproject.toml` declared `readme = "README.md"` before `README.md` was created.
- **Correction**: Created `README.md` in the repository root and re-ran `uv lock && uv sync`, which resolved 38 packages and installed 37 packages cleanly.

### 2. Concurrent Audit Persistence Race Condition (`IntegrityError` in `save_policy_set`)
- **Context**: Running `test_concurrent_audit_requests` (`asyncio.gather` firing 5 concurrent `POST /api/v1/audits/{call_id}/run` requests).
- **Failure**: `test_concurrent_audit_requests` failed with HTTP 500/503 (`assert all(r.status_code == 200 for r in responses)`). `save_policy_set` performed a check-then-insert (`SELECT` followed by `INSERT`) on `policy_definitions`, causing concurrent transactions to collide on `uq_policy_definitions_id_version`.
- **Correction**: Wrapped each policy insert in a savepoint (`async with self.session.begin_nested():`) catching `IntegrityError` when another concurrent transaction inserted the same `(policy_id, version)` first. Re-ran `uv run pytest -v`: 31/31 tests passed in 0.56s.

### 3. CLI Package Import Warning (`RuntimeWarning` in `watchtower.cli`)
- **Context**: Running `uv run python -m watchtower.cli demo`.
- **Failure**: Python emitted `RuntimeWarning: 'watchtower.cli.__main__' found in sys.modules after import of package 'watchtower.cli'`, because `src/watchtower/cli/__init__.py` eagerly imported `watchtower.cli.__main__`.
- **Correction**: Removed the eager import from `src/watchtower/cli/__init__.py`.

### 4. Linting and Formatting Violations (`ruff check`)
- **Context**: Running `uv run ruff check src tests`.
- **Failure**: Reported 50 lint/formatting issues (unsorted imports, `UP038` tuple in `isinstance`, `SIM102` nested `if`, and `E501` line length > 100).
- **Correction**: Applied `ruff check --fix` and manual line wrapping where needed.

### 5. Hypothesis Stateful Counterexample: `INV-002` Disagreement on `RECORDING_STOPPED` (`REG-004`)
- **Context**: Running `VoiceAgentTraceStateMachine` in `tests/property/test_stateful_and_properties.py`.
- **Failure**: Hypothesis found and shrunk a minimal counterexample (`CALL_STARTED` -> `RECORDING_STOPPED` -> `CALL_ENDED`) where Engine A returned `NOT_APPLICABLE` (only checking `start_indices` and `revocation_indices`) while Engine B and `IndependentOracle` returned `PASS`.
- **Correction**: Saved the shrunk counterexample as [REG-004_recording_stopped_without_start.json](file:///Users/sarvyagyaprakash/DRIVE/CODE/MIRROR%20YUBI/tests/regression/cases/REG-004_recording_stopped_without_start.json) and updated Engine A's `_eval_recording_consent` to also treat `stop_indices` as triggering `INV-002`.

### 6. Engine A False Negative on Re-Escalation (`REG-005`)
- **Context**: Probing differential disagreements between Engine A and Engine B on `INV-005`.
- **Failure**: On `CALL_STARTED -> ESCALATION_REQUESTED -> HUMAN_TRANSFER_COMPLETED -> ESCALATION_REQUESTED -> ACTION_EXECUTED`, Engine A returned `PASS` because `_eval_escalation` only checked `first_esc = esc_indices[0]` against `first_clearance`, ignoring the second escalation. Engine B and `IndependentOracle` returned `VIOLATION`.
- **Correction**: Saved [REG-005_re_escalation_without_new_clearance.json](file:///Users/sarvyagyaprakash/DRIVE/CODE/MIRROR%20YUBI/tests/regression/cases/REG-005_re_escalation_without_new_clearance.json) and updated `_eval_escalation` to check `last_esc > last_clearance` for each protected event.

### 7. LangGraph Checkpointer Serialization Mismatch (`UnicodeDecodeError`)
- **Context**: Running `test_langgraph_checkpoint_interrupt_and_resume_across_restart` in `tests/integration/test_phase_c_redis_langgraph.py`.
- **Failure**: `JsonPlusSerializer.dumps_typed(metadata)` produced `msgpack` bytes (`0x85...`), but `SQLAlchemyCheckpointSaver.aget_tuple` hardcoded `("json", row.metadata_blob)` on deserialization, raising `UnicodeDecodeError`.
- **Correction**: Stored both checkpoint and metadata serializer types in `type_str` (`"{ckpt_type}|{meta_type}"`) and implemented `aput_writes` with `LangGraphWriteModel` so `aget_state` and `Command(resume=...)` work across worker restarts.


