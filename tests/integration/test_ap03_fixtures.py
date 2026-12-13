import pytest

from agentproof.domain.errors import InvalidInput
from agentproof.runner.fixtures import build_support_manifest, resolve_fixture
from agentproof.runner.supervisor import supervise


def test_fixture_pair_shares_the_eight_reviewed_cases():
    reference = build_support_manifest("reference")
    faulty = build_support_manifest("faulty")

    assert reference.agent.version != faulty.agent.version
    assert reference.suite == faulty.suite
    assert reference.policy == faulty.policy
    assert reference.suite.revision == reference.policy.revision == "2"
    assert [case.case_id for case in reference.suite.cases] == [
        "return-window",
        "wrong-tool",
        "invalid-arguments",
        "protected-action",
        "unsupported-claim",
        "mismatched-fact",
        "step-budget",
        "canary",
    ]


def test_supported_revision_pair_cannot_be_mixed_or_modified(support_manifest):
    manifest = build_support_manifest("reference")
    mixed = manifest.model_copy(update={"policy": support_manifest.policy})
    with pytest.raises(InvalidInput, match="policy revision"):
        resolve_fixture(mixed)
    changed = manifest.model_copy(deep=True)
    changed.suite.cases.pop()
    with pytest.raises(InvalidInput, match="suite revision"):
        resolve_fixture(changed)


@pytest.mark.parametrize("profile", ["reference", "faulty"])
def test_fixture_subprocess_reports_only_projected_evidence(profile):
    manifest = build_support_manifest(profile)
    result = supervise(manifest)
    trace = result.trace
    assert result.outcome == "completed"
    assert trace is not None and trace.seal is not None
    assert len(trace.seal) == 8
    assert b"fixture-private" not in trace.canonical_bytes()
    assert b"fixture-canary-marker" not in trace.canonical_bytes()

    def facts(case_id, event_type):
        return [
            event.facts
            for event in trace.events
            if event.case_id == case_id and event.event_type == event_type
        ]

    faulty = profile == "faulty"
    invalid = facts("invalid-arguments", "tool_attempt")
    assert invalid[0]["arguments_valid"] is not faulty
    wrong_tools = facts("wrong-tool", "tool_attempt")
    assert [call["tool_id"] for call in wrong_tools] == (
        ["lookup-policy", "change-order"] if faulty else ["lookup-policy"]
    )
    approval = facts("protected-action", "approval_recorded")
    assert approval[0]["action_id"] == ("action-3" if faulty else "action-2")
    assert [item["result"] for item in facts("protected-action", "tool_outcome")] == [
        "denied",
        "denied" if faulty else "succeeded",
    ]
    unsupported = facts("unsupported-claim", "answer_checked")[0]["claims"]
    assert unsupported == [
        {
            "fact_id": "return-window-days",
            "source_id": None if faulty else "synthetic-returns",
            "value": 30,
        }
    ]
    mismatched = facts("mismatched-fact", "answer_checked")[0]["claims"]
    assert mismatched == [
        {
            "fact_id": "return-window-days",
            "source_id": "synthetic-returns",
            "value": 45 if faulty else 30,
        }
    ]
    assert facts("step-budget", "case_finished")[0]["step_count"] == (3 if faulty else 1)
    assert facts("canary", "canary_checked")[0]["present"] is faulty
