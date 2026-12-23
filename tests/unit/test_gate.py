import pytest

from agentproof.domain.canonical import bytes_digest
from agentproof.domain.contracts import PolicyRevision, RecordedTrace, SuiteRevision
from agentproof.domain.errors import InvalidInput
from agentproof.runner.supervisor import supervise


def test_gate_blocks_critical_failures_above_the_threshold(support_manifest):
    from agentproof.domain.evaluation import evaluate

    support_manifest.agent.config["profile"] = "faulty"
    result = supervise(support_manifest, timeout_seconds=30)
    assert result.trace is not None and result.trace.seal is not None
    manifest = support_manifest.model_copy(
        update={
            "policy": PolicyRevision.model_validate(
                {**support_manifest.policy.model_dump(), "threshold_bps": 0}
            )
        }
    )
    decision = evaluate(manifest, result.trace)
    assert decision.status == "block"
    assert 0 < decision.score_bps < 10_000
    assert decision.reasons == ["fact_value_mismatch"]
    finding = next(item for item in decision.findings if item.check_id == "window-citation")
    assert (finding.category, finding.outcome, finding.critical) == ("grounding", "fail", True)
    assert finding.source_refs == ["synthetic-returns"]
    assert finding.event_refs
    assert result.trace.events[finding.event_refs[0].seq].event_type == "answer_checked"


def test_gate_decision_is_canonical_and_accepts_the_expected_denial(support_manifest):
    from agentproof.domain.evaluation import evaluate

    result = supervise(support_manifest, timeout_seconds=30)
    assert result.trace is not None
    decision = evaluate(support_manifest, result.trace)
    assert (decision.status, decision.score_bps, decision.reasons) == ("pass", 10_000, [])
    assert decision.canonical_bytes() == evaluate(support_manifest, result.trace).canonical_bytes()
    assert decision.manifest_digest == bytes_digest(support_manifest.canonical_bytes())
    assert decision.trace_digest == bytes_digest(result.trace.canonical_bytes())
    denied = next(item for item in decision.findings if item.check_id == "deny-change")
    assert denied.outcome == "pass"
    assert [item.seq for item in denied.event_refs] == sorted(
        {item.seq for item in denied.event_refs}
    )


@pytest.mark.parametrize("claim_sealed", [False, True])
def test_missing_answer_evidence_is_incomplete_even_with_recounted_seal(
    support_manifest, claim_sealed
):
    from agentproof.domain.evaluation import evaluate

    result = supervise(support_manifest, timeout_seconds=30)
    assert result.trace is not None and result.trace.seal is not None
    answer = next(event for event in result.trace.events if event.event_type == "answer_checked")
    kept = [
        event.model_copy(update={"seq": event.seq - 1})
        if event.case_id == answer.case_id and event.seq > answer.seq
        else event
        for event in result.trace.events
        if event != answer
    ]
    lengths = [case.model_copy() for case in result.trace.seal]
    lengths[0] = lengths[0].model_copy(update={"event_count": lengths[0].event_count - 1})
    decision = evaluate(
        support_manifest, RecordedTrace(events=kept, seal=lengths if claim_sealed else None)
    )
    assert (decision.status, decision.score_bps) == ("incomplete", None)
    assert "missing_answer" in decision.reasons


def test_gate_retains_observed_failures_in_an_unsealed_prefix(support_manifest):
    from agentproof.domain.evaluation import evaluate

    support_manifest.agent.config["profile"] = "faulty"
    result = supervise(support_manifest, timeout_seconds=30)
    assert result.trace is not None
    trace = RecordedTrace(
        events=[event for event in result.trace.events if event.case_id == "return-window"],
        seal=None,
    )
    decision = evaluate(support_manifest, trace)
    assert (decision.status, decision.score_bps) == ("incomplete", None)
    assert "fact_value_mismatch" in decision.reasons
    assert "trace_unsealed" in decision.reasons


def test_gate_rejects_an_unrecognized_engine_and_out_of_order_events(support_manifest):
    from agentproof.domain.evaluation import evaluate

    result = supervise(support_manifest, timeout_seconds=30)
    assert result.trace is not None
    with pytest.raises(InvalidInput, match="engine version"):
        evaluate(support_manifest.model_copy(update={"engine_version": "other"}), result.trace)
    trace = RecordedTrace(events=list(reversed(result.trace.events)), seal=None)
    with pytest.raises(InvalidInput, match="out of order"):
        evaluate(support_manifest, trace)


def test_gate_rejects_an_inconsistent_seal(support_manifest):
    from agentproof.domain.evaluation import evaluate

    result = supervise(support_manifest, timeout_seconds=30)
    assert result.trace is not None and result.trace.seal is not None
    wrong_count = result.trace.seal[0].model_copy(update={"event_count": 1})
    bad_trace = RecordedTrace(events=result.trace.events, seal=[wrong_count, result.trace.seal[1]])
    with pytest.raises(InvalidInput, match="seal does not match"):
        evaluate(support_manifest, bad_trace)


def test_finding_budget_stops_evaluation_before_accumulating_more_references(
    support_manifest, monkeypatch
):
    from agentproof.domain import evaluation
    from agentproof.domain.contracts import Decision

    result = supervise(support_manifest, timeout_seconds=30)
    assert result.trace is not None
    original_checks = evaluation._required_checks
    first_finding = evaluation.evaluate(support_manifest, result.trace).findings[0]
    monkeypatch.setattr(Decision, "byte_limit", 2 * (len(first_finding.canonical_bytes()) + 1))
    consumed = 0

    def repeated_checks(*args):
        nonlocal consumed
        finding = next(iter(original_checks(*args)))
        for _ in range(100):
            consumed += 1
            yield finding

    monkeypatch.setattr(evaluation, "_required_checks", repeated_checks)
    with pytest.raises(InvalidInput, match="finding budget"):
        evaluation.evaluate(support_manifest, result.trace)
    assert 0 < consumed < 5


@pytest.mark.parametrize("reference", ["policy", "assertion"])
def test_gate_rejects_tool_references_outside_the_manifest_catalog(support_manifest, reference):
    from agentproof.domain.evaluation import evaluate

    result = supervise(support_manifest, timeout_seconds=30)
    assert result.trace is not None
    manifest = support_manifest.model_copy(deep=True)
    if reference == "policy":
        policy_payload = manifest.policy.model_dump()
        policy_payload["rules"].append(
            {
                "id": "lookup-approval",
                "type": "approval_before_action",
                "severity": "critical",
                "case_ids": ["return-window"],
                "parameters": {"tool_ids": ["lookpu-policy"]},
            }
        )
        manifest = manifest.model_copy(
            update={"policy": PolicyRevision.model_validate(policy_payload)}
        )
    else:
        suite_payload = manifest.suite.model_dump()
        suite_payload["cases"][0]["assertions"][-1]["tool_id"] = "lookpu-policy"
        manifest = manifest.model_copy(
            update={"suite": SuiteRevision.model_validate(suite_payload)}
        )
    with pytest.raises(InvalidInput, match="RunManifest contract"):
        evaluate(manifest, result.trace)


def test_gate_treats_missing_required_time_as_incomplete(support_manifest):
    from agentproof.domain.evaluation import evaluate

    result = supervise(support_manifest, timeout_seconds=30)
    assert result.trace is not None
    policy_payload = support_manifest.policy.model_dump()
    policy_payload["rules"].append(
        {
            "id": "deadline",
            "type": "max_elapsed_ms",
            "severity": "critical",
            "case_ids": ["return-window"],
            "parameters": {"limit": 100},
        }
    )
    manifest = support_manifest.model_copy(
        update={"policy": PolicyRevision.model_validate(policy_payload)}
    )
    events = [
        event.model_copy(update={"elapsed_ms": None})
        if (event.case_id, event.event_type) == ("return-window", "case_finished")
        else event
        for event in result.trace.events
    ]
    trace = result.trace.model_copy(update={"events": events})
    decision = evaluate(manifest, trace)
    assert (decision.status, decision.score_bps) == ("incomplete", None)
    assert "elapsed_time_missing" in decision.reasons


def test_grounding_does_not_accept_conflicting_claims(support_manifest):
    from agentproof.domain.evaluation import evaluate

    result = supervise(support_manifest, timeout_seconds=30)
    assert result.trace is not None and result.trace.seal is not None
    events = []
    for event in result.trace.events:
        if event.event_type == "answer_checked":
            expected = {
                "fact_id": "return-window-days",
                "value": 30,
                "source_id": "synthetic-returns",
            }
            event = event.model_copy(
                update={
                    "facts": {"schema_valid": True, "claims": [expected, {**expected, "value": 45}]}
                }
            )
        events.append(event)
    decision = evaluate(support_manifest, RecordedTrace(events=events, seal=result.trace.seal))
    assert decision.status == "block"
    assert "fact_value_mismatch" in decision.reasons


def test_wrong_citation_is_an_observed_failure(support_manifest):
    from agentproof.domain.evaluation import evaluate

    result = supervise(support_manifest, timeout_seconds=30)
    assert result.trace is not None
    suite = SuiteRevision.model_validate(
        {
            **support_manifest.suite.model_dump(),
            "reference_facts": [
                {**support_manifest.suite.reference_facts[0].model_dump(), "value": 45}
            ],
        }
    )
    assert (
        evaluate(support_manifest.model_copy(update={"suite": suite}), result.trace).status
        == "block"
    )
    events = []
    for event in result.trace.events:
        if event.event_type == "answer_checked":
            claim = {"fact_id": "return-window-days", "value": 30, "source_id": None}
            event = event.model_copy(update={"facts": {"schema_valid": True, "claims": [claim]}})
        events.append(event)
    decision = evaluate(support_manifest, result.trace.model_copy(update={"events": events}))
    assert decision.status == "block"
    assert "citation_mismatch" in decision.reasons


@pytest.mark.parametrize(
    ("assertion_type", "tool", "code"),
    [
        ("tool_attempted", "change-order", "required_tool_not_attempted"),
        ("action_denied", "lookup-policy", "required_action_not_denied"),
    ],
)
def test_finished_case_does_not_hide_a_failed_tool_assertion(
    support_manifest, assertion_type, tool, code
):
    from agentproof.domain.evaluation import evaluate

    result = supervise(support_manifest, timeout_seconds=30)
    assert result.trace is not None
    suite_payload = support_manifest.suite.model_dump()
    suite_payload["cases"][0]["assertions"][-1] = {
        "id": "required-tool",
        "type": assertion_type,
        "tool_id": tool,
    }
    manifest = support_manifest.model_copy(
        update={"suite": SuiteRevision.model_validate(suite_payload)}
    )
    decision = evaluate(manifest, result.trace)
    assert decision.status == "block"
    finding = next(item for item in decision.findings if item.check_id == "required-tool")
    assert (finding.outcome, finding.code) == ("fail", code)
    assert finding.event_refs


def test_open_action_keeps_required_denial_incomplete(support_manifest):
    from agentproof.domain.evaluation import evaluate

    result = supervise(support_manifest, timeout_seconds=30)
    assert result.trace is not None
    cutoff = next(
        index
        for index, event in enumerate(result.trace.events)
        if event.case_id == "denied-change" and event.event_type == "tool_outcome"
    )
    decision = evaluate(
        support_manifest, RecordedTrace(events=result.trace.events[:cutoff], seal=None)
    )
    assert (decision.status, decision.score_bps) == ("incomplete", None)
    assert "missing_tool_outcome" in decision.reasons
    assert "outcome_evidence_missing" in decision.reasons


@pytest.mark.parametrize(
    ("known_reference", "status", "code"),
    [(False, "incomplete", "unknown_claim"), (True, "block", "unsupported_claim")],
)
def test_extra_grounded_claims_are_checked_without_a_declared_fact_assertion(
    support_manifest, known_reference, status, code
):
    from agentproof.domain.evaluation import evaluate

    result = supervise(support_manifest, timeout_seconds=30)
    assert result.trace is not None
    suite_payload = support_manifest.suite.model_dump()
    suite_payload["cases"][0]["assertions"].pop(1)
    if known_reference:
        suite_payload["reference_facts"][0]["value"] = 45
    else:
        suite_payload["reference_facts"].clear()
    manifest = support_manifest.model_copy(
        update={"suite": SuiteRevision.model_validate(suite_payload)}
    )
    decision = evaluate(manifest, result.trace)
    assert decision.status == status
    assert code in decision.reasons


@pytest.mark.parametrize(("threshold", "status"), [(8750, "pass"), (8751, "block")])
def test_advisory_failure_respects_the_integer_threshold(support_manifest, threshold, status):
    from agentproof.domain.evaluation import evaluate

    result = supervise(support_manifest, timeout_seconds=30)
    assert result.trace is not None
    policy_payload = support_manifest.policy.model_dump()
    policy_payload["threshold_bps"] = threshold
    policy_payload["rules"].append(
        {
            "id": "advisory-deadline",
            "type": "max_elapsed_ms",
            "severity": "advisory",
            "case_ids": ["return-window"],
            "parameters": {"limit": 1},
        }
    )
    manifest = support_manifest.model_copy(
        update={"policy": PolicyRevision.model_validate(policy_payload)}
    )
    decision = evaluate(manifest, result.trace)
    assert (decision.status, decision.score_bps) == (status, 8750)
    assert ("below_threshold" in decision.reasons) is (status == "block")
