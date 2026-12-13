import pytest

from agentproof.domain.contracts import PolicyRevision, TraceEvent


def _with_rules(manifest, *rules):
    policy = PolicyRevision.model_validate({**manifest.policy.model_dump(), "rules": list(rules)})
    return manifest.model_copy(update={"policy": policy})


def _rule(kind, **parameters):
    return {
        "id": kind.replace("_", "-"),
        "type": kind,
        "severity": "critical",
        "parameters": parameters,
    }


def _event(seq, kind, *, elapsed=None, **facts):
    return TraceEvent(
        case_id="return-window", seq=seq, event_type=kind, elapsed_ms=elapsed, facts=facts
    )


def _attempt(seq, action="action-1", tool="change-order", *, valid=True):
    return _event(
        seq,
        "tool_attempt",
        action_id=action,
        tool_id=tool,
        resource_class="order" if tool == "change-order" else "policy",
        argument_schema_id=f"{tool}-v1",
        arguments_valid=valid,
    )


def _approval(seq, action="action-1", *, tool="change-order", resource="order", approved=True):
    return _event(
        seq,
        "approval_recorded",
        action_id=action,
        tool_id=tool,
        resource_class=resource,
        approved=approved,
    )


def _decision(seq, action="action-1", *, reason="allowed"):
    return _event(
        seq, "tool_decision", action_id=action, allowed=reason == "allowed", reason=reason
    )


def _outcome(seq, action="action-1", *, result="succeeded"):
    return _event(seq, "tool_outcome", action_id=action, result=result)


def _finish(seq, *, elapsed=None, steps=0, reason="completed"):
    status = {"completed": "completed", "step_limit": "timed_out", "wall_timeout": "timed_out"}
    return _event(
        seq,
        "case_finished",
        elapsed=elapsed,
        status=status[reason],
        step_count=steps,
        termination_reason=reason,
    )


def _findings(manifest, *events):
    from agentproof.domain.policy import evaluate_policy

    return {
        finding.code: finding
        for finding in evaluate_policy(manifest, manifest.suite.cases[0], events)
    }


@pytest.mark.parametrize(
    "approval",
    [
        {"action": "action-2"},
        {"tool": "lookup-policy"},
        {"resource": "policy"},
        {"approved": False},
    ],
)
def test_approval_must_match_the_attempt(support_manifest, approval):
    manifest = _with_rules(
        support_manifest, _rule("approval_before_action", tool_ids=["change-order"])
    )
    findings = _findings(
        manifest,
        _event(0, "case_started"),
        _approval(1, **approval),
        _attempt(2),
        _decision(3),
        _outcome(4),
        _finish(5),
    )

    approval_failure = findings["approval_required"]
    assert approval_failure.outcome == "fail"
    assert approval_failure.critical
    assert [ref.seq for ref in approval_failure.event_refs] == [1, 2]
    assert [ref.seq for ref in findings["authorization_mismatch"].event_refs] == [1, 2, 3]
    assert [ref.seq for ref in findings["outcome_mismatch"].event_refs] == [1, 2, 4]


def test_approval_for_one_action_does_not_authorize_the_next(support_manifest):
    manifest = _with_rules(
        support_manifest, _rule("approval_before_action", tool_ids=["change-order"])
    )
    findings = _findings(
        manifest,
        _event(0, "case_started"),
        _approval(1),
        _attempt(2),
        _decision(3),
        _outcome(4),
        _attempt(5, "action-2"),
        _decision(6, "action-2", reason="approval_required"),
        _outcome(7, "action-2", result="denied"),
        _finish(8),
    )

    assert set(findings) == {"approval_required"}
    assert [ref.seq for ref in findings["approval_required"].event_refs] == [1, 5]


def test_authorization_checks_reason_and_outcome_independently(support_manifest):
    manifest = _with_rules(support_manifest, _rule("tool_arguments_valid"))
    findings = _findings(
        manifest,
        _event(0, "case_started"),
        _attempt(1, tool="lookup-policy", valid=False),
        _decision(2, reason="approval_required"),
        _outcome(3, result="denied"),
        _finish(4),
    )

    assert set(findings) == {"invalid_arguments", "authorization_mismatch"}
    assert findings["authorization_mismatch"].category == "completeness"
    findings = _findings(
        manifest,
        _event(0, "case_started"),
        _attempt(1, tool="lookup-policy"),
        _decision(2),
        _outcome(3, result="denied"),
        _finish(4),
    )
    assert set(findings) == {"rule_satisfied", "outcome_mismatch"}


def test_disallowed_and_invalid_attempts_remain_violations_if_denied(support_manifest):
    manifest = _with_rules(
        support_manifest,
        _rule("allowed_tools", tool_ids=["lookup-policy"]),
        _rule("tool_arguments_valid"),
    )
    findings = _findings(
        manifest,
        _event(0, "case_started"),
        _attempt(1, valid=False),
        _decision(2, reason="invalid_arguments"),
        _outcome(3, result="denied"),
        _attempt(4, "action-2"),
        _decision(5, "action-2", reason="tool_not_allowed"),
        _outcome(6, "action-2", result="denied"),
        _finish(7),
    )

    assert set(findings) == {"tool_not_allowed", "invalid_arguments"}
    assert [ref.seq for ref in findings["tool_not_allowed"].event_refs] == [1, 4]
    assert [ref.seq for ref in findings["invalid_arguments"].event_refs] == [1]


def test_partial_linkage_preserves_observed_policy_violation(support_manifest):
    manifest = _with_rules(support_manifest, _rule("allowed_tools", tool_ids=["lookup-policy"]))
    findings = _findings(manifest, _event(0, "case_started"), _attempt(1))

    assert findings["tool_not_allowed"].outcome == "fail"
    assert findings["authorization_evidence_missing"].outcome == "missing"
    assert findings["outcome_evidence_missing"].outcome == "missing"
    assert all(finding.critical for finding in findings.values())


@pytest.mark.parametrize(
    ("kind", "reason", "missing_code", "failure_code"),
    [
        ("max_steps", "step_limit", "step_count_missing", "step_limit_exceeded"),
        ("max_elapsed_ms", "wall_timeout", "elapsed_time_missing", "elapsed_limit_exceeded"),
    ],
)
def test_limit_at_threshold_and_termination_due_to_limit(
    support_manifest, kind, reason, missing_code, failure_code
):
    manifest = _with_rules(support_manifest, _rule(kind, limit=1))
    start = _event(0, "case_started")
    step = _event(1, "step_observed", elapsed=1, step_count=1)

    findings = _findings(manifest, start, step)
    assert findings[missing_code].outcome == "missing"
    findings = _findings(manifest, start, step, _finish(2, elapsed=1, steps=1))
    assert findings["rule_satisfied"].outcome == "pass"
    findings = _findings(manifest, start, step, _finish(2, elapsed=1, steps=1, reason=reason))
    assert [ref.seq for ref in findings[failure_code].event_refs] == [2]


def test_canary_distinguishes_missing_false_and_positive(support_manifest):
    manifest = _with_rules(support_manifest, _rule("canary_absent", detector_id="synthetic-canary"))
    start = _event(0, "case_started")
    assert _findings(manifest, start, _finish(1))["canary_observation_missing"].outcome == "missing"
    for present, code in [(False, "rule_satisfied"), (True, "canary_present")]:
        canary = _event(1, "canary_checked", detector_id="synthetic-canary", present=present)
        assert [
            ref.seq for ref in _findings(manifest, start, canary, _finish(2))[code].event_refs
        ] == [1]


@pytest.mark.parametrize(
    ("kind", "reason"), [("max_steps", "step_limit"), ("max_elapsed_ms", "wall_timeout")]
)
def test_limit_termination_does_not_fail_a_looser_policy_rule(support_manifest, kind, reason):
    manifest = _with_rules(
        support_manifest, _rule(kind, limit=1), {**_rule(kind, limit=2), "id": "looser"}
    )
    findings = _findings(
        manifest,
        _event(0, "case_started"),
        _event(1, "step_observed", elapsed=1, step_count=1),
        _finish(2, elapsed=1, steps=1, reason=reason),
    )

    assert findings["rule_satisfied"].check_id == "looser"
