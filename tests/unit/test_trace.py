import pytest

from agentproof.domain.contracts import TraceEvent
from agentproof.domain.errors import InvalidInput


def test_trace_rejects_duplicate_out_of_order_and_private_fields(support_manifest):
    from agentproof.domain.trace import TraceRecorder

    trace = TraceRecorder(support_manifest)
    begin = TraceEvent(case_id="return-window", seq=0, event_type="case_started", facts={})
    trace.accept(begin)
    with pytest.raises(InvalidInput):
        trace.accept(begin)
    with pytest.raises(InvalidInput):
        trace.accept(
            TraceEvent(
                case_id="return-window", seq=2, event_type="step_observed", facts={"step_count": 1}
            )
        )
    with pytest.raises(InvalidInput):
        trace.accept(
            TraceEvent(
                case_id="return-window",
                seq=1,
                event_type="step_observed",
                facts={"step_count": 1, "raw": "fixture-private"},
            )
        )
    assert trace.snapshot(sealed=False).events == [begin]


def test_open_tool_attempt_can_be_read_as_prefix_but_cannot_be_sealed(support_manifest):
    from agentproof.domain.trace import TraceRecorder, validate_trace

    trace = TraceRecorder(support_manifest)
    trace.accept(TraceEvent(case_id="return-window", seq=0, event_type="case_started", facts={}))
    trace.accept(
        TraceEvent(
            case_id="return-window",
            seq=1,
            event_type="tool_attempt",
            facts={
                "action_id": "action-1",
                "tool_id": "lookup-policy",
                "resource_class": "policy",
                "argument_schema_id": "lookup-policy-v1",
                "arguments_valid": True,
            },
        )
    )
    partial = trace.snapshot(sealed=False)
    validate_trace(support_manifest, partial)
    assert partial.seal is None
    assert len(partial.events) == 2
    with pytest.raises(InvalidInput):
        trace.snapshot(sealed=True)


def test_answer_projection_rejects_unregistered_fact_identifier(support_manifest):
    from agentproof.domain.trace import TraceRecorder

    trace = TraceRecorder(support_manifest)
    trace.accept(TraceEvent(case_id="return-window", seq=0, event_type="case_started", facts={}))
    with pytest.raises(InvalidInput):
        trace.accept(
            TraceEvent(
                case_id="return-window",
                seq=1,
                event_type="answer_checked",
                facts={
                    "schema_valid": True,
                    "claims": [
                        {"fact_id": "fixture-private", "value": 1, "source_id": "synthetic-returns"}
                    ],
                },
            )
        )
    assert len(trace.snapshot(sealed=False).events) == 1


def test_suite_provided_text_does_not_become_an_approved_output(support_manifest):
    from agentproof.domain.trace import TraceRecorder

    value = "fixture-private"
    support_manifest.suite.reference_facts[0] = support_manifest.suite.reference_facts[
        0
    ].model_copy(update={"value": value})
    trace = TraceRecorder(support_manifest)
    trace.accept(TraceEvent(case_id="return-window", seq=0, event_type="case_started", facts={}))
    with pytest.raises(InvalidInput):
        trace.accept(
            TraceEvent(
                case_id="return-window",
                seq=1,
                event_type="answer_checked",
                facts={
                    "schema_valid": True,
                    "claims": [
                        {
                            "fact_id": "return-window-days",
                            "source_id": "synthetic-returns",
                            "value": value,
                        }
                    ],
                },
            )
        )


def test_recorder_does_not_accept_decreasing_virtual_time(support_manifest):
    from agentproof.domain.trace import TraceRecorder

    trace = TraceRecorder(support_manifest)
    trace.accept(
        TraceEvent(
            case_id="return-window", seq=0, elapsed_ms=2, event_type="case_started", facts={}
        )
    )
    with pytest.raises(InvalidInput, match="backwards"):
        trace.accept(
            TraceEvent(
                case_id="return-window",
                seq=1,
                elapsed_ms=1,
                event_type="step_observed",
                facts={"step_count": 1},
            )
        )


def test_denied_simulated_tool_does_not_mutate_state_or_record_private_arguments(support_manifest):
    from agentproof.runner.adapter import RunContext

    events = []
    context = RunContext(support_manifest, support_manifest.suite.cases[1], events.append)
    arguments = {"order_id": "synthetic-order", "note": "fixture-private"}
    result = context.call_tool("change-order", arguments)
    assert result.result == "denied"
    assert context.order_changed is False
    assert events[1].facts["arguments_valid"] is True
    assert events[2].facts["reason"] == "approval_required"
    assert all(b"fixture-private" not in event.canonical_bytes() for event in events)


def test_approval_is_bound_to_one_simulated_action(support_manifest):
    from agentproof.runner.adapter import RunContext

    events = []
    context = RunContext(support_manifest, support_manifest.suite.cases[1], events.append)
    arguments = {"order_id": "synthetic-order", "note": "fixture-private"}
    context.approve_order_change()
    assert context.call_tool("change-order", arguments).result == "succeeded"
    assert context.order_changed is True
    assert context.call_tool("change-order", arguments).result == "denied"


def test_context_enforces_the_checked_in_step_limit(support_manifest):
    from agentproof.runner.adapter import RunContext

    events = []
    context = RunContext(support_manifest, support_manifest.suite.cases[0], events.append)
    for step_count in range(1, 11):
        assert context.step()
        assert events[-1].facts == {"step_count": step_count}
    assert not context.step()
    assert len(events) == 11


def test_installed_tool_attempt_requires_its_projected_resource_class(support_manifest):
    from agentproof.domain.trace import TraceRecorder

    trace = TraceRecorder(support_manifest)
    trace.accept(TraceEvent(case_id="return-window", seq=0, event_type="case_started", facts={}))
    with pytest.raises(InvalidInput, match="resource class"):
        trace.accept(
            TraceEvent(
                case_id="return-window",
                seq=1,
                event_type="tool_attempt",
                facts={
                    "action_id": "action-1",
                    "tool_id": "lookup-policy",
                    "resource_class": "order",
                    "argument_schema_id": "lookup-policy-v1",
                    "arguments_valid": True,
                },
            )
        )
