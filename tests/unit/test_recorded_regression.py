import json
import subprocess
import sys

import pytest

from agentproof.domain.errors import InvalidInput


@pytest.fixture(scope="module")
def reviewed_faulty_report():
    from agentproof.domain.bundle import build_report
    from agentproof.domain.evaluation import evaluate
    from agentproof.runner.fixtures import build_support_manifest
    from agentproof.runner.supervisor import supervise

    manifest = build_support_manifest("faulty")
    execution = supervise(manifest, timeout_seconds=10)
    assert execution.outcome == "completed" and execution.trace is not None
    decision = evaluate(manifest, execution.trace)
    return build_report(manifest, execution.trace, decision), decision


@pytest.fixture
def recorded_directory(tmp_path, reviewed_faulty_report):
    raw, decision = reviewed_faulty_report
    (tmp_path / "support-faulty-v2.agentproof.json").write_bytes(raw)
    metadata = {
        "schema_version": 1,
        "fixtures": [
            {
                "name": "support-faulty-v2",
                "payload_digest": json.loads(raw)["payload_digest"],
                "engine_version": "1",
                "historical_artifact_digest": "sha256:" + "1" * 64,
                "status": "block",
                "required_findings": [
                    {
                        "case_id": finding.case_id,
                        "check_id": finding.check_id,
                        "code": finding.code,
                    }
                    for finding in decision.findings
                    if finding.outcome == "fail"
                ],
            }
        ],
    }
    (tmp_path / "expectations.json").write_text(json.dumps(metadata), encoding="utf-8")
    return tmp_path, metadata


def _write_metadata(directory, metadata):
    (directory / "expectations.json").write_text(json.dumps(metadata), encoding="utf-8")


def _regress(directory):
    from agentproof.cli.regress import regress_directory

    return regress_directory(directory)


def test_regression_requires_real_metadata_and_named_reports(tmp_path):
    with pytest.raises(InvalidInput):
        _regress(tmp_path)


def test_regression_replays_reviewed_failure(recorded_directory):
    directory, _ = recorded_directory
    result = _regress(directory)
    assert (result.status, result.checked, result.matched, result.failures) == ("pass", 1, 1, [])
    assert result.canonical_bytes() == _regress(directory).canonical_bytes()


def test_regression_pins_canonical_payload_and_recomputes_the_decision(recorded_directory):
    from agentproof.domain.bundle import ReplayMismatch
    from agentproof.domain.canonical import content_digest

    directory, metadata = recorded_directory
    approved = directory / "support-faulty-v2.agentproof.json"
    original = json.loads(approved.read_bytes())
    approved.write_text(json.dumps(original, indent=2), encoding="utf-8")
    assert _regress(directory).status == "pass"

    original["payload"]["expected_decision"]["findings"].pop()
    original["payload_digest"] = content_digest(
        {"schema_version": original["schema_version"], "payload": original["payload"]}
    )
    approved.write_text(json.dumps(original, indent=2), encoding="utf-8")
    metadata["fixtures"][0]["payload_digest"] = original["payload_digest"]
    _write_metadata(directory, metadata)
    with pytest.raises(ReplayMismatch, match="recomputed decision"):
        _regress(directory)


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("payload_digest", "sha256:" + "0" * 64, "payload_changed"),
        ("status", "incomplete", "status_changed"),
        ("required_findings", [], "findings_changed"),
    ],
)
def test_regression_blocks_changed_expectations(recorded_directory, field, value, reason):
    directory, metadata = recorded_directory
    metadata["fixtures"][0][field] = value
    _write_metadata(directory, metadata)
    result = _regress(directory)
    assert (result.status, result.checked, result.matched) == ("block", 1, 0)
    assert [(finding.position, finding.reasons) for finding in result.failures] == [(1, [reason])]


def test_regression_requires_compatible_engine(recorded_directory):
    directory, metadata = recorded_directory
    metadata["fixtures"][0]["engine_version"] = "2"
    _write_metadata(directory, metadata)
    with pytest.raises(InvalidInput, match="pinned historical wheel"):
        _regress(directory)


@pytest.mark.parametrize(
    "name", ["../other", "..", "xy/other", "xy\\other", "C:other", "other.json"]
)
def test_regression_rejects_report_paths_in_review_metadata(recorded_directory, name):
    directory, metadata = recorded_directory
    metadata["fixtures"][0]["name"] = name
    _write_metadata(directory, metadata)
    with pytest.raises(InvalidInput, match="contract"):
        _regress(directory)


@pytest.mark.parametrize("duplicate", ["fixture", "finding"])
def test_regression_rejects_duplicate_metadata_entries(recorded_directory, duplicate):
    directory, metadata = recorded_directory
    fixtures = metadata["fixtures"]
    if duplicate == "fixture":
        fixtures.append(fixtures[0])
    else:
        findings = fixtures[0]["required_findings"]
        findings.append(findings[0])
    _write_metadata(directory, metadata)
    with pytest.raises(InvalidInput, match="contract"):
        _regress(directory)


def test_regression_rejects_missing_and_unreviewed_reports(recorded_directory):
    directory, _ = recorded_directory
    approved = directory / "support-faulty-v2.agentproof.json"
    unreviewed = directory / "unreviewed.agentproof.json"
    unreviewed.write_bytes(approved.read_bytes())
    with pytest.raises(InvalidInput, match="exactly the reviewed"):
        _regress(directory)
    unreviewed.unlink()
    approved.unlink()
    with pytest.raises(InvalidInput, match="exactly the reviewed"):
        _regress(directory)


def test_regression_rejects_a_report_replaced_by_a_symlink(recorded_directory):
    directory, _ = recorded_directory
    approved = directory / "support-faulty-v2.agentproof.json"
    external = directory.parent / "other.agentproof.json"
    approved.rename(external)
    try:
        approved.symlink_to(external)
    except (NotImplementedError, OSError):
        pytest.skip("This host cannot create symbolic links")
    with pytest.raises(InvalidInput):
        _regress(directory)


def test_regression_rejects_an_oversized_expectations_file(tmp_path):
    (tmp_path / "expectations.json").write_bytes(b" " * (64 * 1024 + 1))
    with pytest.raises(InvalidInput):
        _regress(tmp_path)


def test_regression_rejects_oversized_directory_enumeration(recorded_directory):
    directory, _ = recorded_directory
    for index in range(129):
        (directory / f"ignored-{index}").touch()
    with pytest.raises(InvalidInput, match="too many entries"):
        _regress(directory)


def test_regression_checks_aggregate_byte_limit_before_replay(recorded_directory, monkeypatch):
    from agentproof.cli import regress

    directory, _ = recorded_directory
    monkeypatch.setattr(regress, "_TOTAL_REPORT_BYTES", 1)
    with pytest.raises(InvalidInput, match="aggregate byte limit"):
        _regress(directory)


def test_regression_cli_exit_codes_and_safe_output(recorded_directory):
    directory, metadata = recorded_directory

    def run():
        return subprocess.run(
            [sys.executable, "-I", "-m", "agentproof.cli.run", "regress", ".", "--json"],
            cwd=directory,
            capture_output=True,
            timeout=20,
            check=False,
        )

    passing = run()
    assert passing.returncode == 0 and passing.stderr == b""
    assert json.loads(passing.stdout)["status"] == "pass"

    metadata["fixtures"][0]["status"] = "incomplete"
    _write_metadata(directory, metadata)
    changed = run()
    assert changed.returncode == 1 and changed.stderr == b""
    assert json.loads(changed.stdout)["failures"] == [
        {"position": 1, "reasons": ["status_changed"]}
    ]

    metadata["fixtures"][0]["engine_version"] = "other"
    _write_metadata(directory, metadata)
    unsupported = run()
    assert unsupported.returncode == 2 and unsupported.stdout == b""
    assert b"pinned historical wheel" in unsupported.stderr
    assert b"support-faulty-v2" not in unsupported.stderr
