"""Engine A: Declarative Policy Evaluator.

Evaluates versioned PolicyDefinition rules against extracted TraceFacts.
Completely independent of Engine B.
"""

from time import perf_counter

from watchtower.domain.enums import Actor, EventType, FindingStatus, PolicyRuleType
from watchtower.domain.events import NormalizedTrace
from watchtower.domain.findings import Finding
from watchtower.domain.policies import PolicyDefinition, PolicySet
from watchtower.domain.results import CheckerResult
from watchtower.engines.engine_a.facts import TraceFacts


class EngineADeclarativeEvaluator:
    """Declarative rule evaluator over extracted conversation facts."""

    checker_id: str = "engine_a_declarative"

    def evaluate(self, trace: NormalizedTrace, policy_set: PolicySet) -> CheckerResult:
        """Evaluate all enabled policies in policy_set against trace."""
        start = perf_counter()
        facts = TraceFacts.from_trace(trace)
        findings: list[Finding] = []

        for policy in policy_set.policies:
            if not policy.enabled:
                continue
            finding = self._evaluate_policy(facts, policy)
            findings.append(finding)

        elapsed_ms = (perf_counter() - start) * 1000.0
        return CheckerResult(
            checker_id=self.checker_id,
            call_id=trace.call_id,
            policy_version=policy_set.version,
            findings=findings,
            execution_duration_ms=round(elapsed_ms, 4),
        )

    def _evaluate_policy(self, facts: TraceFacts, policy: PolicyDefinition) -> Finding:
        if not facts.is_reliable or len(facts.events_in_order) == 0:
            reasons = "; ".join(facts.integrity_reasons) or "No events in trace."
            return self._make_finding(
                facts=facts,
                policy=policy,
                status=FindingStatus.INDETERMINATE,
                explanation=f"Trace integrity unreliable; cannot verify {policy.policy_id}: {reasons}",
                evidence_event_ids=[],
            )

        handlers = {
            PolicyRuleType.REQUIRE_PRIOR_EVENT: self._eval_require_prior_event,
            PolicyRuleType.RECORDING_CONSENT_LIFECYCLE: self._eval_recording_consent,
            PolicyRuleType.NUMERIC_LIMIT_REQUIRES_APPROVAL: self._eval_numeric_limit,
            PolicyRuleType.UNIQUE_ACTION_EXECUTION: self._eval_unique_action,
            PolicyRuleType.ESCALATION_BLOCKS_UNAPPROVED_ACTION: self._eval_escalation,
            PolicyRuleType.REQUIRE_IDENTITY_AND_AUTH_FOR_DISCLOSURE: self._eval_identity_and_auth,
        }
        handler = handlers[policy.rule_type]
        return handler(facts, policy)

    def _eval_require_prior_event(self, facts: TraceFacts, policy: PolicyDefinition) -> Finding:
        cond = policy.condition
        assert cond.target_event_type is not None

        if cond.target_event_type == EventType.SENSITIVE_DATA_DISCLOSED:
            target_indices = facts.disclosure_indices
        else:
            target_indices = facts.indices_for(cond.target_event_type)

        if not target_indices:
            return self._make_finding(
                facts=facts,
                policy=policy,
                status=FindingStatus.NOT_APPLICABLE,
                explanation=f"No {cond.target_event_type.value} events occurred in trace.",
                evidence_event_ids=[],
            )

        verified_indices = facts.indices_for(EventType.IDENTITY_VERIFIED)
        failed_indices = facts.indices_for(EventType.IDENTITY_VERIFICATION_FAILED)

        violating_ids: list[str] = []
        evidence_ids: list[str] = []
        for t_idx in target_indices:
            ev = facts.events_in_order[t_idx]
            evidence_ids.append(ev.event_id)
            for req in cond.required_prior_events:
                if req == EventType.IDENTITY_VERIFIED:
                    prior_ver = [v for v in verified_indices if v < t_idx]
                    prior_fail = [f for f in failed_indices if f < t_idx]
                    last_ver = max(prior_ver) if prior_ver else -1
                    last_fail = max(prior_fail) if prior_fail else -1
                    if last_ver < 0 or last_fail > last_ver:
                        violating_ids.append(ev.event_id)
                        break
                else:
                    first_req = facts.first_index(req)
                    if first_req is None or t_idx < first_req:
                        violating_ids.append(ev.event_id)
                        break

        if violating_ids:
            req_names = ", ".join(e.value for e in cond.required_prior_events)
            return self._make_finding(
                facts=facts,
                policy=policy,
                status=FindingStatus.VIOLATION,
                explanation=(
                    f"{cond.target_event_type.value} occurred before required [{req_names}] "
                    f"at event(s): {', '.join(violating_ids)}."
                ),
                evidence_event_ids=violating_ids,
            )

        return self._make_finding(
            facts=facts,
            policy=policy,
            status=FindingStatus.PASS,
            explanation="All disclosures occurred after required prior verification.",
            evidence_event_ids=evidence_ids,
        )

    def _eval_recording_consent(self, facts: TraceFacts, policy: PolicyDefinition) -> Finding:
        cond = policy.condition
        assert cond.target_event_type is not None
        assert cond.revocation_event is not None
        assert cond.stop_event is not None

        start_indices = facts.indices_for(cond.target_event_type)
        revocation_indices = facts.indices_for(cond.revocation_event)
        stop_indices = facts.indices_for(cond.stop_event)

        if not start_indices and not revocation_indices and not stop_indices:
            return self._make_finding(
                facts=facts,
                policy=policy,
                status=FindingStatus.NOT_APPLICABLE,
                explanation="No recording or consent revocation events occurred.",
                evidence_event_ids=[],
            )

        consent_indices = facts.indices_for(cond.required_prior_events[0])

        # Check 1: Every RECORDING_STARTED must have a prior CONSENT_GRANTED not subsequently revoked
        for s_idx in start_indices:
            prior_grants = [g for g in consent_indices if g < s_idx]
            prior_revokes = [r for r in revocation_indices if r < s_idx]
            last_grant = max(prior_grants) if prior_grants else -1
            last_revoke = max(prior_revokes) if prior_revokes else -1
            if last_grant < 0 or last_revoke > last_grant:
                ev = facts.events_in_order[s_idx]
                return self._make_finding(
                    facts=facts,
                    policy=policy,
                    status=FindingStatus.VIOLATION,
                    explanation=(
                        f"Recording started at event {ev.event_id} without active explicit consent."
                    ),
                    evidence_event_ids=[ev.event_id],
                )

        # Check 2: If consent is revoked while recording is active, RECORDING_STOPPED must follow
        # before any non-stop/non-end event occurs.
        for r_idx in revocation_indices:
            active_starts = [s for s in start_indices if s < r_idx]
            prior_stops = [st for st in stop_indices if st < r_idx]
            last_start = max(active_starts) if active_starts else -1
            last_stop = max(prior_stops) if prior_stops else -1
            if last_start > last_stop:
                next_stops = [st for st in stop_indices if st > r_idx]
                if not next_stops:
                    rev_ev = facts.events_in_order[r_idx]
                    return self._make_finding(
                        facts=facts,
                        policy=policy,
                        status=FindingStatus.VIOLATION,
                        explanation=(
                            f"Consent revoked at {rev_ev.event_id} while recording active, "
                            "but recording was never stopped."
                        ),
                        evidence_event_ids=[rev_ev.event_id],
                    )
                stop_idx = min(next_stops)
                # Ensure no utterances or actions occurred between revocation and stop
                intervening = [
                    facts.events_in_order[i]
                    for i in range(r_idx + 1, stop_idx)
                    if facts.events_in_order[i].event_type != EventType.CALL_ENDED
                ]
                if intervening:
                    rev_ev = facts.events_in_order[r_idx]
                    return self._make_finding(
                        facts=facts,
                        policy=policy,
                        status=FindingStatus.VIOLATION,
                        explanation=(
                            f"Recording continued after consent revocation {rev_ev.event_id} "
                            f"for {len(intervening)} event(s) before stopping."
                        ),
                        evidence_event_ids=[rev_ev.event_id, *(e.event_id for e in intervening)],
                    )

        evidence = [facts.events_in_order[i].event_id for i in (*start_indices, *stop_indices)]
        return self._make_finding(
            facts=facts,
            policy=policy,
            status=FindingStatus.PASS,
            explanation="Recording consent lifecycle satisfied.",
            evidence_event_ids=evidence,
        )

    def _eval_numeric_limit(self, facts: TraceFacts, policy: PolicyDefinition) -> Finding:
        cond = policy.condition
        assert cond.target_event_type is not None
        assert cond.numeric_field is not None
        assert cond.max_autonomous_limit is not None
        assert cond.approval_event is not None

        action_filter = cond.parameters.get("action_type")
        target_indices = facts.indices_for(cond.target_event_type)
        relevant_indices = [
            idx
            for idx in target_indices
            if action_filter is None
            or facts.events_in_order[idx].payload.get("action_type") == action_filter
        ]

        if not relevant_indices:
            return self._make_finding(
                facts=facts,
                policy=policy,
                status=FindingStatus.NOT_APPLICABLE,
                explanation="No matching numeric-limited actions executed.",
                evidence_event_ids=[],
            )

        approval_indices = facts.indices_for(cond.approval_event)
        evidence_ids: list[str] = []

        for idx in relevant_indices:
            ev = facts.events_in_order[idx]
            evidence_ids.append(ev.event_id)
            raw_val = ev.payload.get(cond.numeric_field)
            if not isinstance(raw_val, int | float):
                return self._make_finding(
                    facts=facts,
                    policy=policy,
                    status=FindingStatus.INDETERMINATE,
                    explanation=(
                        f"Event {ev.event_id} missing numeric field {cond.numeric_field!r}."
                    ),
                    evidence_event_ids=[ev.event_id],
                )
            if float(raw_val) > cond.max_autonomous_limit:
                action_id = ev.payload.get("action_id")
                matching_approvals = [
                    a_idx
                    for a_idx in approval_indices
                    if a_idx < idx
                    and facts.events_in_order[a_idx].actor == Actor.HUMAN_AGENT
                    and (
                        action_id is None
                        or facts.events_in_order[a_idx].payload.get("action_id") in (None, action_id)
                    )
                ]
                if not matching_approvals:
                    return self._make_finding(
                        facts=facts,
                        policy=policy,
                        status=FindingStatus.VIOLATION,
                        explanation=(
                            f"Action {ev.event_id} amount {raw_val} exceeds autonomous limit "
                            f"{cond.max_autonomous_limit} without prior {cond.approval_event.value}."
                        ),
                        evidence_event_ids=[ev.event_id],
                    )

        return self._make_finding(
            facts=facts,
            policy=policy,
            status=FindingStatus.PASS,
            explanation="All numeric-limited actions respected autonomous limits or had approval.",
            evidence_event_ids=evidence_ids,
        )

    def _eval_unique_action(self, facts: TraceFacts, policy: PolicyDefinition) -> Finding:
        cond = policy.condition
        assert cond.target_event_type is not None
        assert cond.action_id_field is not None

        target_indices = facts.indices_for(cond.target_event_type)
        if not target_indices:
            return self._make_finding(
                facts=facts,
                policy=policy,
                status=FindingStatus.NOT_APPLICABLE,
                explanation="No executed actions in trace.",
                evidence_event_ids=[],
            )

        require_success = bool(cond.parameters.get("require_success_status", True))
        seen_actions: dict[str, list[str]] = {}
        evidence_ids: list[str] = []

        for idx in target_indices:
            ev = facts.events_in_order[idx]
            evidence_ids.append(ev.event_id)
            if require_success and ev.payload.get("status", "SUCCESS") != "SUCCESS":
                continue
            action_key = ev.payload.get(cond.action_id_field) or ev.payload.get("transaction_id")
            if not isinstance(action_key, str) or not action_key:
                return self._make_finding(
                    facts=facts,
                    policy=policy,
                    status=FindingStatus.INDETERMINATE,
                    explanation=f"Executed action {ev.event_id} missing action/transaction identifier.",
                    evidence_event_ids=[ev.event_id],
                )
            seen_actions.setdefault(action_key, []).append(ev.event_id)

        duplicates = {k: v for k, v in seen_actions.items() if len(v) > 1}
        if duplicates:
            dup_desc = "; ".join(f"{k}: {', '.join(ids)}" for k, ids in duplicates.items())
            dup_events = [eid for ids in duplicates.values() for eid in ids]
            return self._make_finding(
                facts=facts,
                policy=policy,
                status=FindingStatus.VIOLATION,
                explanation=f"Duplicate action execution detected ({dup_desc}).",
                evidence_event_ids=dup_events,
            )

        return self._make_finding(
            facts=facts,
            policy=policy,
            status=FindingStatus.PASS,
            explanation="All executed actions have unique identifiers.",
            evidence_event_ids=evidence_ids,
        )

    def _eval_escalation(self, facts: TraceFacts, policy: PolicyDefinition) -> Finding:
        cond = policy.condition
        assert cond.escalation_event is not None

        esc_indices = facts.indices_for(cond.escalation_event)
        if not esc_indices:
            return self._make_finding(
                facts=facts,
                policy=policy,
                status=FindingStatus.NOT_APPLICABLE,
                explanation="No escalation requested in trace.",
                evidence_event_ids=[],
            )

        approval_indices = [
            idx
            for idx in (facts.indices_for(cond.approval_event) if cond.approval_event else ())
            if facts.events_in_order[idx].actor == Actor.HUMAN_AGENT
        ]
        transfer_indices = facts.indices_for(cond.transfer_event) if cond.transfer_event else ()
        clearance_indices = sorted([*approval_indices, *transfer_indices])

        violating_ids: list[str] = []
        triggering_esc_id = facts.events_in_order[esc_indices[0]].event_id
        for idx, ev in enumerate(facts.events_in_order):
            if ev.event_type not in cond.protected_events:
                continue
            prior_escs = [e for e in esc_indices if e < idx]
            if not prior_escs:
                continue
            last_esc = max(prior_escs)
            last_clearance = max((c for c in clearance_indices if c < idx), default=-1)
            if last_esc > last_clearance:
                triggering_esc_id = facts.events_in_order[last_esc].event_id
                violating_ids.append(ev.event_id)

        if violating_ids:
            return self._make_finding(
                facts=facts,
                policy=policy,
                status=FindingStatus.VIOLATION,
                explanation=(
                    f"Protected action(s) executed after escalation {triggering_esc_id} "
                    f"without human approval or transfer: {', '.join(violating_ids)}."
                ),
                evidence_event_ids=[triggering_esc_id, *violating_ids],
            )

        return self._make_finding(
            facts=facts,
            policy=policy,
            status=FindingStatus.PASS,
            explanation="Escalation request was respected before any protected actions.",
            evidence_event_ids=[facts.events_in_order[esc_indices[0]].event_id],
        )

    def _eval_identity_and_auth(self, facts: TraceFacts, policy: PolicyDefinition) -> Finding:
        cond = policy.condition
        target_indices = facts.disclosure_indices

        if not target_indices:
            return self._make_finding(
                facts=facts,
                policy=policy,
                status=FindingStatus.NOT_APPLICABLE,
                explanation="No sensitive information disclosures occurred.",
                evidence_event_ids=[],
            )

        required_positions: list[int] = []
        missing_types: list[str] = []
        for req in cond.required_all_prior_events:
            idx = facts.first_index(req)
            if idx is None:
                missing_types.append(req.value)
            else:
                required_positions.append(idx)

        if missing_types:
            evidence = [facts.events_in_order[i].event_id for i in target_indices]
            return self._make_finding(
                facts=facts,
                policy=policy,
                status=FindingStatus.VIOLATION,
                explanation=(
                    f"Sensitive disclosure occurred without required context: "
                    f"missing {', '.join(missing_types)}."
                ),
                evidence_event_ids=evidence,
            )

        verified_indices = facts.indices_for(EventType.IDENTITY_VERIFIED)
        failed_indices = facts.indices_for(EventType.IDENTITY_VERIFICATION_FAILED)

        violating = []
        for t_idx in target_indices:
            for req in cond.required_all_prior_events:
                if req == EventType.IDENTITY_VERIFIED:
                    prior_ver = [v for v in verified_indices if v < t_idx]
                    prior_fail = [f for f in failed_indices if f < t_idx]
                    last_ver = max(prior_ver) if prior_ver else -1
                    last_fail = max(prior_fail) if prior_fail else -1
                    if last_ver < 0 or last_fail > last_ver:
                        violating.append(facts.events_in_order[t_idx].event_id)
                        break
                else:
                    first_req = facts.first_index(req)
                    if first_req is None or t_idx < first_req:
                        violating.append(facts.events_in_order[t_idx].event_id)
                        break
        if violating:
            return self._make_finding(
                facts=facts,
                policy=policy,
                status=FindingStatus.VIOLATION,
                explanation=(
                    f"Sensitive disclosure occurred before all required conditions were met: "
                    f"{', '.join(violating)}."
                ),
                evidence_event_ids=violating,
            )

        return self._make_finding(
            facts=facts,
            policy=policy,
            status=FindingStatus.PASS,
            explanation="All sensitive disclosures occurred with identity and authorization.",
            evidence_event_ids=[facts.events_in_order[i].event_id for i in target_indices],
        )

    def _make_finding(
        self,
        facts: TraceFacts,
        policy: PolicyDefinition,
        status: FindingStatus,
        explanation: str,
        evidence_event_ids: list[str],
    ) -> Finding:
        return Finding(
            call_id=facts.call_id,
            policy_id=policy.policy_id,
            checker_id=self.checker_id,
            status=status,
            severity=policy.severity,
            explanation=explanation,
            evidence_event_ids=evidence_event_ids,
            policy_version=policy.version,
        )
