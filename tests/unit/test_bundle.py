import json

import pytest

from agentproof.domain.bundle import (
    ReplayMismatch,
    ReportIntegrityError,
    UnsupportedEvaluatorVersion,
    UnsupportedReportVersion,
    UnsupportedTraceVersion,
    build_report,
    replay_report,
)
from agentproof.domain.canonical import MAX_REPORT_BYTES, bytes_digest, canonical_bytes
from agentproof.domain.contracts import RecordedTrace, RunManifest
from agentproof.domain.errors import InvalidInput
from agentproof.domain.evaluation import evaluate
from agentproof.domain.trace import TraceRecorder
from agentproof.runner.fixtures import build_support_manifest, execute_fixture


def _record(manifest):
    recorder = TraceRecorder(manifest)
    execute_fixture(manifest, recorder.accept)
    return recorder.snapshot(sealed=True)


@pytest.fixture
def faulty_report():
    manifest = build_support_manifest("faulty")
    trace = _record(manifest)
    decision = evaluate(manifest, trace)
    return manifest, trace, decision, build_report(manifest, trace, decision)


def _rehash(value):
    material = {key: part for key, part in value.items() if key != "payload_digest"}
    value["payload_digest"] = bytes_digest(canonical_bytes(material))
    return canonical_bytes(value)


def test_round_trip_recomputes_every_finding_and_digest(faulty_report, monkeypatch):
    from agentproof.domain import bundle

    manifest, trace, decision, raw = faulty_report
    assert raw == build_report(manifest, trace, decision)
    assert raw == canonical_bytes(json.loads(raw))
    monkeypatch.setattr(bundle, "evaluate", spy := _EvaluationSpy())
    result = replay_report(json.dumps(json.loads(raw), indent=2).encode())
    assert spy.observed == [(manifest, trace)]
    assert result.decision.canonical_bytes() == decision.canonical_bytes()
    assert result.original_decision_digest == result.reproduced_decision_digest
    assert result.reproduced_decision_digest == bytes_digest(decision.canonical_bytes())
    assert result.payload_digest == json.loads(raw)["payload_digest"]
    assert (result.schema_version, result.engine_version, result.trace_schema_version) == (
        1,
        "1",
        1,
    )
    assert b"fixture-private" not in raw
    events = {(event.case_id, event.seq) for event in trace.events}
    sources = {fact.source_id for fact in manifest.suite.reference_facts}
    for finding in result.decision.findings:
        assert all((ref.case_id, ref.seq) in events for ref in finding.event_refs)
        assert set(finding.source_refs) <= sources


class _EvaluationSpy:
    def __init__(self):
        self.observed = []

    def __call__(self, manifest, trace):
        self.observed.append((manifest, trace))
        return evaluate(manifest, trace)


def test_export_unavailable_for_passing_runs_and_stale_decisions(faulty_report):
    manifest, trace, decision, _ = faulty_report
    reference = build_support_manifest("reference")
    reference_trace = _record(reference)
    passing = evaluate(reference, reference_trace)
    with pytest.raises(InvalidInput, match="blocked or incomplete"):
        build_report(reference, reference_trace, passing)
    changed = decision.model_copy(update={"score_bps": 100})
    with pytest.raises(ReplayMismatch):
        build_report(manifest, trace, changed)


def test_matching_pass_is_replayable_as_a_verdict(faulty_report):
    _, _, _, raw = faulty_report
    reference = build_support_manifest("reference")
    trace = _record(reference)
    decision = evaluate(reference, trace)
    data = json.loads(raw)
    data["payload"] = {
        "manifest": reference.model_dump(),
        "trace": trace.model_dump(),
        "expected_decision": decision.model_dump(),
    }
    assert replay_report(_rehash(data)).decision == decision


def test_replay_uses_the_embedded_revisions_without_installing_them(faulty_report):
    manifest, trace, _, _ = faulty_report
    raw_manifest = manifest.model_dump()
    raw_manifest["suite"]["revision"] = "reviewed-suite-snapshot"
    raw_manifest["policy"]["revision"] = "reviewed-policy-snapshot"
    changed_manifest = RunManifest.model_validate(raw_manifest)
    decision = evaluate(changed_manifest, trace)
    replayed = replay_report(build_report(changed_manifest, trace, decision))
    assert replayed.decision == decision
    assert replayed.decision.manifest_digest == bytes_digest(changed_manifest.canonical_bytes())


def test_changed_content_fails_original_payload_digest(faulty_report):
    _, _, _, raw = faulty_report
    data = json.loads(raw)
    data["payload"]["expected_decision"]["score_bps"] = 100
    with pytest.raises(ReportIntegrityError, match="payload digest"):
        replay_report(canonical_bytes(data))


@pytest.mark.parametrize("component", ["manifest", "trace"])
def test_rehashing_outer_report_does_not_replace_original_snapshot_digests(
    faulty_report, component
):
    _, _, _, raw = faulty_report
    data = json.loads(raw)
    if component == "manifest":
        data["payload"][component]["suite"]["revision"] = "different"
    else:
        data["payload"][component]["events"][0]["elapsed_ms"] = None
    with pytest.raises(ReportIntegrityError, match=f"{component} digest"):
        replay_report(_rehash(data))


@pytest.mark.parametrize("change", ["reorder", "event_ref", "source_ref", "duplicate_finding"])
def test_rehashed_findings_must_match_full_recomputed_decision(faulty_report, change):
    _, _, _, raw = faulty_report
    data = json.loads(raw)
    findings = data["payload"]["expected_decision"]["findings"]
    if change == "reorder":
        findings.reverse()
    elif change == "event_ref":
        with_events = next(finding for finding in findings if finding["event_refs"])
        with_events["event_refs"][0]["seq"] = 999
    elif change == "source_ref":
        with_source = next(finding for finding in findings if finding["source_refs"])
        with_source["source_refs"] = ["unrelated-corpus"]
    else:
        findings.append(findings[0])
    with pytest.raises(ReplayMismatch, match="recomputed decision"):
        replay_report(_rehash(data))


def test_rehashed_missing_evidence_fails_closed(faulty_report):
    manifest, trace, decision, raw = faulty_report
    prefix = RecordedTrace(events=trace.events[:3], seal=None)
    incomplete = evaluate(manifest, prefix)
    assert incomplete.status == "incomplete"
    assert replay_report(build_report(manifest, prefix, incomplete)).decision == incomplete

    data = json.loads(raw)
    data["payload"]["trace"] = prefix.model_dump()
    data["payload"]["expected_decision"] = {
        **decision.model_dump(),
        "status": "pass",
        "score_bps": 10000,
        "trace_digest": bytes_digest(prefix.canonical_bytes()),
    }
    with pytest.raises(ReplayMismatch):
        replay_report(_rehash(data))


def test_duplicate_trace_observation_fails_during_recomputation(faulty_report):
    _, _, _, raw = faulty_report
    data = json.loads(raw)
    trace = data["payload"]["trace"]
    trace["events"].insert(1, trace["events"][0])
    data["payload"]["expected_decision"]["trace_digest"] = bytes_digest(canonical_bytes(trace))
    with pytest.raises(InvalidInput, match="sequence is out of order"):
        replay_report(_rehash(data))


@pytest.mark.parametrize(
    ("location", "field", "value", "error"),
    [
        (None, "schema_version", 2, UnsupportedReportVersion),
        ("manifest", "engine_version", "unknown", UnsupportedEvaluatorVersion),
        ("manifest", "trace_schema_version", 2, UnsupportedTraceVersion),
        ("trace", "schema_version", 2, UnsupportedTraceVersion),
    ],
)
def test_unknown_versions_have_typed_errors(faulty_report, location, field, value, error):
    _, _, _, raw = faulty_report
    data = json.loads(raw)
    section = data if location is None else data["payload"][location]
    section[field] = value
    with pytest.raises(error, match="version"):
        replay_report(_rehash(data))


@pytest.mark.parametrize(
    "raw",
    [
        b"[]",
        b'{"schema_version":1,"schema_version":1}',
        b'{"schema_version":1.0}',
        b'{"schema_version":1e0}',
        b'{"schema_version":9007199254740992}',
        b'{"schema_version":true}',
        b"\x80",
        b"[" * 40 + b"]" * 40,
    ],
)
def test_malformed_reports_rejected(raw):
    with pytest.raises(InvalidInput):
        replay_report(raw)


def test_oversized_report_and_individually_oversized_section_are_rejected(faulty_report):
    with pytest.raises(InvalidInput, match="byte limit"):
        replay_report(b" " * (MAX_REPORT_BYTES + 1))
    _, _, _, raw = faulty_report
    data = json.loads(raw)
    data["payload"]["manifest"]["agent"]["config"]["oversized"] = "x" * RunManifest.byte_limit
    with pytest.raises(InvalidInput, match="byte limit"):
        replay_report(_rehash(data))


def test_extra_fields_and_omitted_snapshot_fields_rejected(faulty_report):
    _, _, _, raw = faulty_report
    data = json.loads(raw)
    data["payload"]["unknown"] = {}
    with pytest.raises(InvalidInput, match="payload.*shape"):
        replay_report(_rehash(data))

    data = json.loads(raw)
    manifest = data["payload"]["manifest"]
    del manifest["schema_version"]
    hashes = data["payload"]["expected_decision"]
    hashes["manifest_digest"] = bytes_digest(canonical_bytes(manifest))
    with pytest.raises(InvalidInput, match="normalized snapshot"):
        replay_report(_rehash(data))


def test_malformed_versions_and_unknown_shape_are_distinct_from_unsupported_versions(faulty_report):
    _, _, _, raw = faulty_report
    data = json.loads(raw)
    data["unexpected"] = True
    with pytest.raises(InvalidInput, match="envelope shape"):
        replay_report(_rehash(data))

    data = json.loads(raw)
    manifest = data["payload"]["manifest"]
    manifest["engine_version"] = 1
    with pytest.raises(InvalidInput, match="evaluator version must use an identifier"):
        replay_report(_rehash(data))
    manifest["engine_version"] = "1"
    manifest["trace_schema_version"] = "1"
    with pytest.raises(InvalidInput, match="trace schema version must use an integer"):
        replay_report(_rehash(data))


def test_rehashed_malformed_snapshot_is_rejected_as_invalid(faulty_report):
    _, _, _, raw = faulty_report
    data = json.loads(raw)
    trace = data["payload"]["trace"]
    trace["events"][0]["event_type"] = "unknown"
    data["payload"]["expected_decision"]["trace_digest"] = bytes_digest(canonical_bytes(trace))
    with pytest.raises(InvalidInput, match="RecordedTrace contract"):
        replay_report(_rehash(data))
