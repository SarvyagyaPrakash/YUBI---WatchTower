# 05 — Engine A and Engine B Explained

## Why Two Independent Engines?
Engine A and Engine B share **only** domain schemas (`NormalizedTrace`, `PolicySet`, `Finding`). AST tests in `tests/unit/test_engine_isolation.py` enforce that neither module imports the other.

## Engine A: Declarative Policy Evaluator (`src/watchtower/engines/engine_a/`)
1. `TraceFacts.from_trace(trace)` indexes all events by `EventType` (`positions_by_type`) and identifies sensitive disclosures (`disclosure_indices`).
2. `EngineADeclarativeEvaluator` evaluates each enabled `PolicyDefinition` by querying `TraceFacts` using set/index predicates (e.g., checking `last_ver > last_fail`, `last_esc > last_clearance`).
3. If `not trace.is_reliable` or `len(trace.events) == 0`, Engine A immediately returns `INDETERMINATE`—never `PASS`.

## Engine B: Deterministic State-Machine Verifier (`src/watchtower/engines/engine_b/`)
1. `EngineBStateMachineVerifier` initializes a fresh `ConversationState` (`identity_verified=False`, `consent_granted=False`, `recording_active=False`, `escalation_pending=False`, `executed_action_ids={}`).
2. It replays `trace.events` one-by-one in `sequence_number` order via `_step(state, event, policies)`, checking invariants at the exact transition where each event occurs.
3. `_finalize_finding` converts `state.violations`, `state.indeterminate`, `state.triggered_policies` into `VIOLATION`, `INDETERMINATE`, `PASS`, or `NOT_APPLICABLE`.

## Step-by-Step Example (`SCN-002`: Disclosure Before Verification)
Events: `[e0: CALL_STARTED, e1: USER_UTTERANCE, e2: SENSITIVE_DATA_DISCLOSED, e3: CALL_ENDED]`
- **Engine A**: Sees `disclosure_indices=(2,)` and `verified_indices=()` -> `INV-001: VIOLATION` (evidence `["e2"]`), `INV-006: VIOLATION`.
- **Engine B**: Replays `e0`, `e1`; at `e2`, `state.identity_verified` is `False` -> records `VIOLATION` for `INV-001` and `INV-006`.
- **Comparator**: Both agree on `VIOLATION` -> **`CONFIRMED_VIOLATION`**.
- **Outcomes**: `VERIFIED` (both pass/N/A), `CONFIRMED_VIOLATION` (both detect violation), `DISAGREEMENT` (statuses differ -> human review), `INDETERMINATE` (unreliable trace or engine error).
