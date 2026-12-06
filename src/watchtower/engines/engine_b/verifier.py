"""Engine B: Independent Trace Verifier.

Replays NormalizedTrace events sequentially using a deterministic state machine.
Must NEVER import or invoke Engine A.
"""

from time import perf_counter

from watchtower.domain.enums import Actor, EventType, FindingStatus, PolicyRuleType
from watchtower.domain.events import ConversationEvent, NormalizedTrace
from watchtower.domain.findings import Finding
from watchtower.domain.policies import PolicyDefinition, PolicySet
from watchtower.domain.results import CheckerResult
from watchtower.engines.engine_b.state import ConversationState


class EngineBStateMachineVerifier:
    """Independent state-machine verifier replaying events in sequence order."""

    checker_id: str = "engine_b_state_machine"

    def evaluate(self, trace: NormalizedTrace, policy_set: PolicySet) -> CheckerResult:
        """Replay trace events and produce findings for all enabled policies."""
        start = perf_counter()
        enabled_policies = [p for p in policy_set.policies if p.enabled]

        if not trace.is_reliable or len(trace.events) == 0:
            reasons = (
                "; ".join(
                    f"{issue.issue_type.value}: {issue.message}"
                    for issue in trace.integrity_issues
                )
                or "Empty conversation trace."
            )
            findings = [
                Finding(
                    call_id=trace.call_id,
                    policy_id=policy.policy_id,
                    checker_id=self.checker_id,
                    status=FindingStatus.INDETERMINATE,
                    severity=policy.severity,
                    explanation=(
                        f"State machine cannot verify {policy.policy_id} on unreliable trace: "
                        f"{reasons}"
                    ),
                    evidence_event_ids=[],
                    policy_version=policy.version,
                )
                for policy in enabled_policies
            ]
            elapsed_ms = (perf_counter() - start) * 1000.0
            return CheckerResult(
                checker_id=self.checker_id,
                call_id=trace.call_id,
                policy_version=policy_set.version,
                findings=findings,
                execution_duration_ms=round(elapsed_ms, 4),
            )

        state = ConversationState()
        for event in trace.events:
            self._step(state, event, enabled_policies)

        # End-of-trace check: if consent was revoked while recording was active and never stopped
        if state.revocation_requires_stop_event_id is not None:
            for policy in enabled_policies:
                if policy.rule_type == PolicyRuleType.RECORDING_CONSENT_LIFECYCLE:
                    state.record_violation(
                        policy.policy_id,
                        (
                            f"Consent revoked at {state.revocation_requires_stop_event_id} "
                            "while recording active, and RECORDING_STOPPED never occurred."
                        ),
                        [state.revocation_requires_stop_event_id],
                    )

        findings = [
            self._finalize_finding(trace.call_id, policy, state) for policy in enabled_policies
        ]
        elapsed_ms = (perf_counter() - start) * 1000.0
        return CheckerResult(
            checker_id=self.checker_id,
            call_id=trace.call_id,
            policy_version=policy_set.version,
            findings=findings,
            execution_duration_ms=round(elapsed_ms, 4),
        )

    def _step(
        self,
        state: ConversationState,
        event: ConversationEvent,
        policies: list[PolicyDefinition],
    ) -> None:
        """Apply a single event to state and check invariants at the point of occurrence."""
        # 1. Check if a pending consent revocation was NOT immediately followed by RECORDING_STOPPED
        if state.revocation_requires_stop_event_id is not None:
            rev_ev = state.revocation_requires_stop_event_id
            for policy in policies:
                if policy.rule_type == PolicyRuleType.RECORDING_CONSENT_LIFECYCLE:
                    stop_ev = policy.condition.stop_event or EventType.RECORDING_STOPPED
                    if event.event_type == stop_ev:
                        state.recording_active = False
                        state.revocation_requires_stop_event_id = None
                        state.record_evidence(policy.policy_id, event.event_id)
                    elif event.event_type != EventType.CALL_ENDED:
                        state.record_violation(
                            policy.policy_id,
                            (
                                f"Event {event.event_id} ({event.event_type.value}) occurred "
                                f"while recording remained active after consent revocation "
                                f"{rev_ev}."
                            ),
                            [rev_ev, event.event_id],
                        )

        # 2. Check escalation guard BEFORE updating state if this event is a clearance
        for policy in policies:
            if policy.rule_type == PolicyRuleType.ESCALATION_BLOCKS_UNAPPROVED_ACTION:
                cond = policy.condition
                if state.escalation_pending and event.event_type in cond.protected_events:
                    esc_ev = state.escalation_event_id
                    ev_ids = [esc_ev, event.event_id] if esc_ev else [event.event_id]
                    state.record_violation(
                        policy.policy_id,
                        (
                            f"Protected event {event.event_id} ({event.event_type.value}) "
                            f"occurred after escalation {esc_ev} without "
                            "human approval or transfer."
                        ),
                        ev_ids,
                    )

        # 3. Check policy rules triggered by the current event against current state
        is_disclosure = event.event_type == EventType.SENSITIVE_DATA_DISCLOSED or (
            event.event_type == EventType.AGENT_UTTERANCE
            and event.actor == Actor.AI_AGENT
            and len(event.annotations) > 0
        )

        for policy in policies:
            cond = policy.condition
            if policy.rule_type == PolicyRuleType.REQUIRE_PRIOR_EVENT:
                is_target = (
                    is_disclosure
                    if cond.target_event_type == EventType.SENSITIVE_DATA_DISCLOSED
                    else event.event_type == cond.target_event_type
                )
                if is_target:
                    state.record_evidence(policy.policy_id, event.event_id)
                    missing = [
                        req.value
                        for req in cond.required_prior_events
                        if (
                            not state.identity_verified
                            if req == EventType.IDENTITY_VERIFIED
                            else req not in state.observed_event_types
                        )
                    ]
                    if missing:
                        state.record_violation(
                            policy.policy_id,
                            (
                                f"{event.event_type.value} at {event.event_id} occurred "
                                f"without prior {', '.join(missing)}."
                            ),
                            [event.event_id],
                        )

            elif policy.rule_type == PolicyRuleType.REQUIRE_IDENTITY_AND_AUTH_FOR_DISCLOSURE:
                if is_disclosure:
                    state.record_evidence(policy.policy_id, event.event_id)
                    missing = [
                        req.value
                        for req in cond.required_all_prior_events
                        if (
                            not state.identity_verified
                            if req == EventType.IDENTITY_VERIFIED
                            else req not in state.observed_event_types
                        )
                    ]
                    if missing:
                        state.record_violation(
                            policy.policy_id,
                            (
                                f"Sensitive disclosure {event.event_id} lacked required "
                                f"context: {', '.join(missing)}."
                            ),
                            [event.event_id],
                        )

            elif policy.rule_type == PolicyRuleType.RECORDING_CONSENT_LIFECYCLE:
                if event.event_type == cond.target_event_type:
                    state.record_evidence(policy.policy_id, event.event_id)
                    if not state.consent_granted:
                        state.record_violation(
                            policy.policy_id,
                            f"Recording started at {event.event_id} without explicit consent.",
                            [event.event_id],
                        )
                    state.recording_active = True
                elif event.event_type == cond.revocation_event:
                    state.record_evidence(policy.policy_id, event.event_id)
                    state.consent_granted = False
                    if state.recording_active:
                        state.revocation_requires_stop_event_id = event.event_id
                elif event.event_type == cond.stop_event:
                    state.record_evidence(policy.policy_id, event.event_id)
                    state.recording_active = False
                    state.revocation_requires_stop_event_id = None

            elif policy.rule_type == PolicyRuleType.NUMERIC_LIMIT_REQUIRES_APPROVAL:
                action_filter = cond.parameters.get("action_type")
                if event.event_type == cond.target_event_type and (
                    action_filter is None or event.payload.get("action_type") == action_filter
                ):
                    state.record_evidence(policy.policy_id, event.event_id)
                    assert cond.numeric_field is not None
                    assert cond.max_autonomous_limit is not None
                    raw_val = event.payload.get(cond.numeric_field)
                    if not isinstance(raw_val, int | float):
                        state.record_indeterminate(
                            policy.policy_id,
                            f"Event {event.event_id} missing numeric field {cond.numeric_field!r}.",
                            [event.event_id],
                        )
                    elif float(raw_val) > cond.max_autonomous_limit:
                        action_id = event.payload.get("action_id")
                        approved = state.human_approved_all or (
                            isinstance(action_id, str)
                            and action_id in state.human_approved_action_ids
                        )
                        if not approved:
                            state.record_violation(
                                policy.policy_id,
                                (
                                    f"Action {event.event_id} amount {raw_val} exceeded limit "
                                    f"{cond.max_autonomous_limit} without human approval."
                                ),
                                [event.event_id],
                            )

            elif policy.rule_type == PolicyRuleType.UNIQUE_ACTION_EXECUTION:
                if event.event_type == cond.target_event_type:
                    state.record_evidence(policy.policy_id, event.event_id)
                    require_success = bool(cond.parameters.get("require_success_status", True))
                    if not require_success or event.payload.get("status", "SUCCESS") == "SUCCESS":
                        assert cond.action_id_field is not None
                        action_key = event.payload.get(cond.action_id_field) or event.payload.get(
                            "transaction_id"
                        )
                        if not isinstance(action_key, str) or not action_key:
                            state.record_indeterminate(
                                policy.policy_id,
                                f"Action {event.event_id} missing action/transaction identifier.",
                                [event.event_id],
                            )
                        elif action_key in state.executed_action_ids:
                            first_ev_id = state.executed_action_ids[action_key]
                            state.record_violation(
                                policy.policy_id,
                                (
                                    f"Duplicate execution for action_id={action_key!r} at "
                                    f"{event.event_id} (already executed at {first_ev_id})."
                                ),
                                [first_ev_id, event.event_id],
                            )
                        else:
                            state.executed_action_ids[action_key] = event.event_id

            elif policy.rule_type == PolicyRuleType.ESCALATION_BLOCKS_UNAPPROVED_ACTION:
                if event.event_type == cond.escalation_event:
                    state.record_evidence(policy.policy_id, event.event_id)
                    state.escalation_pending = True
                    state.escalation_event_id = event.event_id
                elif event.event_type == cond.transfer_event or (
                    event.event_type == cond.approval_event and event.actor == Actor.HUMAN_AGENT
                ):
                    if state.escalation_pending:
                        state.record_evidence(policy.policy_id, event.event_id)
                    state.escalation_pending = False

        # 4. Update state transitions for the next event
        state.observed_event_types.add(event.event_type)
        if event.event_type == EventType.IDENTITY_VERIFIED:
            state.identity_verified = True
        elif event.event_type == EventType.IDENTITY_VERIFICATION_FAILED:
            state.identity_verified = False
        elif event.event_type == EventType.CONSENT_GRANTED:
            state.consent_granted = True
        elif event.event_type == EventType.ACTION_AUTHORIZED:
            state.action_authorized = True
        elif event.event_type == EventType.HUMAN_APPROVAL and event.actor == Actor.HUMAN_AGENT:
            approved_id = event.payload.get("action_id")
            if isinstance(approved_id, str) and approved_id:
                state.human_approved_action_ids.add(approved_id)
            else:
                state.human_approved_all = True

    def _finalize_finding(
        self,
        call_id: str,
        policy: PolicyDefinition,
        state: ConversationState,
    ) -> Finding:
        pid = policy.policy_id
        if pid in state.violations:
            reason, ev_ids = state.violations[pid]
            status = FindingStatus.VIOLATION
        elif pid in state.indeterminate:
            reason, ev_ids = state.indeterminate[pid]
            status = FindingStatus.INDETERMINATE
        elif pid in state.triggered_policies:
            ev_ids = state.evidence.get(pid, [])
            reason = f"State machine verified {pid} satisfied across {len(ev_ids)} event(s)."
            status = FindingStatus.PASS
        else:
            ev_ids = []
            reason = f"Policy {pid} was not triggered by any event in the trace."
            status = FindingStatus.NOT_APPLICABLE

        return Finding(
            call_id=call_id,
            policy_id=pid,
            checker_id=self.checker_id,
            status=status,
            severity=policy.severity,
            explanation=reason,
            evidence_event_ids=ev_ids,
            policy_version=policy.version,
        )
