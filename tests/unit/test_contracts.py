import json
from uuid import UUID

import pytest
from pydantic import ValidationError


def test_agent_registration_rejects_unknown_fields_and_invalid_keys():
    from agentproof.domain.contracts import AgentSpec

    with pytest.raises(ValidationError):
        AgentSpec.model_validate({"key": "wrong key", "display_name": "Support"})
    with pytest.raises(ValidationError):
        AgentSpec.model_validate({"key": "support", "display_name": "Support", "unknown": True})


def test_agent_display_name_rejects_nul_before_sqlite():
    from agentproof.domain.contracts import AgentSpec

    with pytest.raises(ValidationError):
        AgentSpec(key="support", display_name="\x00")


@pytest.mark.parametrize("numeric", [b"1.5", b"1.0", b"1e0", b"9007199254740992"])
def test_version_raw_registration_rejects_non_replayable_numbers(numeric):
    from agentproof.domain.contracts import AgentVersionSpec
    from agentproof.domain.errors import InvalidInput

    raw = b'{"version":"1","adapter_id":"support","config":{"thresholds":[' + numeric + b"]}}"
    with pytest.raises(InvalidInput):
        AgentVersionSpec.from_json(raw)


def test_version_config_rejects_python_decimal_and_accepts_fixed_scale_values():
    from agentproof.domain.contracts import AgentVersionSpec

    with pytest.raises(ValidationError):
        AgentVersionSpec.model_validate(
            {"version": "1", "adapter_id": "support", "config": {"settings": [{"limit": 1.5}]}}
        )
    native = {"settings": [{"temperature_milli": 150, "threshold": "1.50"}]}
    spec = AgentVersionSpec(version="1", adapter_id="support", config=native)
    assert AgentVersionSpec.from_json(spec.canonical_bytes()) == spec


def test_version_config_is_capped_at_sixteen_kibibytes():
    from agentproof.domain.contracts import AgentVersionSpec

    with pytest.raises(ValidationError):
        AgentVersionSpec.model_validate(
            {"version": "1", "adapter_id": "support", "config": {"large": "z" * 16384}}
        )


def test_run_request_accepts_json_uuids_and_rejects_malformed_ids():
    from agentproof.domain.contracts import RunRequest
    from agentproof.domain.errors import InvalidInput

    value = "00000000-0000-0000-0000-000000000001"
    raw = json.dumps(
        dict.fromkeys(
            ("request_key", "agent_version_id", "suite_revision_id", "policy_revision_id"), value
        )
    )
    assert RunRequest.from_json(raw).request_key == UUID(value)
    with pytest.raises(InvalidInput):
        RunRequest.from_json(raw.replace(value, "wrong"))


def test_suite_and_policy_reject_duplicate_identifiers_and_invalid_references():
    from agentproof.domain.contracts import PolicyRevision, RunManifest, SuiteRevision

    case = {
        "case_id": "answer",
        "expected_terminal_status": "completed",
        "assertions": [{"id": "answer-status", "type": "answer_valid"}],
    }
    suite = {"key": "demo", "revision": "1", "cases": [case, case]}
    with pytest.raises(ValidationError):
        SuiteRevision.model_validate(suite)
    suite["cases"] = [case]
    rule = {
        "id": "max",
        "type": "max_steps",
        "severity": "critical",
        "case_ids": ["other-case"],
        "parameters": {"limit": 10},
    }
    policy = {"key": "demo-policy", "revision": "1", "threshold_bps": 10000, "rules": [rule, rule]}
    with pytest.raises(ValidationError):
        PolicyRevision.model_validate(policy)
    policy["rules"] = [rule]
    with pytest.raises(ValidationError, match="unknown case"):
        RunManifest.model_validate(
            {
                "agent": {
                    "key": "support",
                    "version": "1",
                    "adapter_id": "support",
                    "adapter_revision": "1",
                    "tool_schema_revisions": {},
                    "config": {},
                },
                "suite": suite,
                "policy": policy,
                "engine_version": "1",
            }
        )


def test_partial_trace_has_a_valid_shape_and_preserves_opening_observation():
    from agentproof.domain.contracts import RecordedTrace

    trace = RecordedTrace.model_validate(
        {
            "events": [
                {"case_id": "answer", "seq": 0, "event_type": "case_started", "facts": {}},
            ],
            "seal": None,
        }
    )
    assert trace.seal is None
    assert RecordedTrace.from_json(trace.canonical_bytes()) == trace


def test_boolean_schema_version_is_rejected_at_both_entry_points():
    from agentproof.domain.contracts import RecordedTrace
    from agentproof.domain.errors import InvalidInput

    body = {"schema_version": True, "events": [], "seal": None}
    with pytest.raises(ValidationError):
        RecordedTrace.model_validate(body)
    with pytest.raises(InvalidInput):
        RecordedTrace.from_json(json.dumps(body))


def test_native_contract_rejects_replay_unsafe_facts_and_counters():
    from agentproof.domain.contracts import LimitParameters, ReferenceFact, TraceEvent

    for value in (9_007_199_254_740_992, "\ud800", 1.0):
        with pytest.raises(ValidationError):
            ReferenceFact.model_validate(
                {"source_id": "policy", "fact_id": "limit", "value": value, "excerpt": "Example"}
            )
    with pytest.raises(ValidationError):
        LimitParameters(limit=9_007_199_254_740_992)
    with pytest.raises(ValidationError):
        TraceEvent(
            case_id="answer",
            seq=0,
            event_type="case_started",
            elapsed_ms=9_007_199_254_740_992,
            facts={},
        )


def test_registration_reserves_schema_nesting_for_the_portable_envelope():
    from agentproof.domain.contracts import AgentVersionSpec, TraceEvent

    nested = 0
    for _ in range(27):
        nested = [nested]
    spec = AgentVersionSpec(version="1", adapter_id="support", config={"nested": nested})
    assert AgentVersionSpec.from_json(spec.canonical_bytes()) == spec
    with pytest.raises(ValidationError):
        AgentVersionSpec(version="1", adapter_id="support", config={"nested": [nested]})
    with pytest.raises(ValidationError):
        TraceEvent(case_id="a", seq=0, event_type="case_started", facts={"nested": nested})
