# AI Assistance Log

- **Assistant Used:** Antigravity (Gemini-based coding agent)
- **Scope:** Project scaffolding, Pydantic/SQLAlchemy/FastAPI modules, Redis Streams + outbox, LangGraph checkpointer, React/Vite UI, test suites, and documentation.
- **Verification Policy:** Every module was validated locally via `uv`, `pytest`, `mypy`, `npm run build`, and live `uvicorn` checks.

---

## Real Bugs Caught & Fixed During Development

1. **Missing `README.md` broke editable install (`hatchling`)**
   - *Symptom:* `uv lock && uv sync` failed with `OSError: Readme file does not exist: README.md`.
   - *Fix:* Created `README.md` before running `uv sync`.

2. **Concurrent policy upsert race (`IntegrityError` in `save_policy_set`)**
   - *Symptom:* `test_concurrent_audit_requests` failed (`500`/`503`) when 5 parallel requests all saw `existing is None` and tried to insert the same `(policy_id, version)`.
   - *Fix:* Wrapped each insert in `async with self.session.begin_nested():` catching `IntegrityError`. Verified with 5 concurrent requests passing.

3. **Hypothesis stateful counterexample on `INV-002` (`REG-004`)**
   - *Symptom:* `VoiceAgentTraceStateMachine` shrunk a minimal failing trace (`CALL_STARTED -> RECORDING_STOPPED -> CALL_ENDED`) where Engine A returned `NOT_APPLICABLE` while Engine B and `IndependentOracle` returned `PASS`.
   - *Fix:* Saved `tests/regression/cases/REG-004_recording_stopped_without_start.json` and updated Engine A's `_eval_recording_consent` to treat `stop_indices` as triggering `INV-002`.

4. **Engine A false negative on re-escalation (`REG-005`)**
   - *Symptom:* On `ESCALATION_REQUESTED -> HUMAN_TRANSFER_COMPLETED -> ESCALATION_REQUESTED -> ACTION_EXECUTED`, Engine A only checked `first_esc` against `first_clearance` and returned `PASS`, missing the second escalation.
   - *Fix:* Saved `tests/regression/cases/REG-005_re_escalation_without_new_clearance.json` and updated `_eval_escalation` to check `last_esc > last_clearance` per protected event.

5. **LangGraph checkpointer `msgpack` `UnicodeDecodeError`**
   - *Symptom:* `aget_state` crashed because `JsonPlusSerializer.dumps_typed(metadata)` emitted `msgpack` bytes (`0x85...`), while `aget_tuple` hardcoded `"json"` on load.
   - *Fix:* Stored `"{ckpt_type}|{meta_type}"` in `type_str` and implemented `aput_writes` via `LangGraphWriteModel`.

6. **Duplicate `OutboxEventModel` definition in `models.py`**
   - *Symptom:* `pytest` collection raised `InvalidRequestError: Table 'outbox_events' is already defined`.
   - *Fix:* Removed the duplicate model block from `src/watchtower/persistence/models.py`.

7. **Low-contrast leftover dark-theme inline colors in React pages**
   - *Symptom:* After switching to the `#F7F7F2` / `#FFFFFF` editorial theme, `#cbd5e1` text on white cards was nearly unreadable and `.grid-2` clipped horizontally.
   - *Fix:* Replaced leftover hex colors across 6 pages with `#171E19` / `#555D57` and constrained `.grid-2` to `repeat(2, minmax(0, 1fr))`.
