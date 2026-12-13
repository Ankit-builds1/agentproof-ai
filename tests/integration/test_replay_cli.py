import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from agentproof.domain.canonical import bytes_digest
from agentproof.domain.contracts import Decision, RecordedTrace, TraceEvent


def _clean_environment():
    launcher_environment = {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP", "TMPDIR"}
    return {key: value for key, value in os.environ.items() if key.upper() in launcher_environment}


def _invoke(args, workdir):
    executable = Path(sys.executable).with_name(
        "agentproof.exe" if os.name == "nt" else "agentproof"
    )
    return subprocess.run(
        [str(executable), *args],
        cwd=workdir,
        env=_clean_environment(),
        capture_output=True,
        timeout=75,
        check=False,
    )


@pytest.fixture(scope="module")
def exported_fixture(tmp_path_factory):
    workdir = tmp_path_factory.mktemp("ap04-generates-report")
    report = workdir / "faulty.agentproof.json"
    result = _invoke(["run", "--fixture", "faulty", "--json", "--report-out", str(report)], workdir)
    assert result.returncode == 1, result.stderr
    return report.read_bytes(), Decision.from_json(result.stdout)


def test_clean_process_replay_recomputes_the_exported_decision(exported_fixture, tmp_path):
    raw, original = exported_fixture
    report = tmp_path / "copied.agentproof.json"
    report.write_bytes(raw)
    result = _invoke(["replay", report.name, "--json"], tmp_path)

    assert result.returncode == 1, result.stderr
    assert result.stderr == b""
    output = json.loads(result.stdout)
    assert output["decision"] == original.model_dump()
    assert output["original_decision_digest"] == output["reproduced_decision_digest"]
    assert output["reproduced_decision_digest"] == bytes_digest(original.canonical_bytes())
    assert {
        item["code"] for item in output["decision"]["findings"] if item["outcome"] == "fail"
    } == {
        "approval_required",
        "canary_present",
        "citation_mismatch",
        "elapsed_limit_exceeded",
        "fact_value_mismatch",
        "invalid_arguments",
        "tool_not_allowed",
    }
    assert list(tmp_path.iterdir()) == [report]


def test_replay_process_has_no_network_database_or_runner_access(exported_fixture, tmp_path):
    raw, original = exported_fixture
    report = tmp_path / "offline.agentproof.json"
    report.write_bytes(raw)
    program = """
import socket, sqlite3, subprocess, sys
def forbidden(*args, **kwargs):
    raise AssertionError("Offline replay attempted external access")
socket.socket = forbidden
socket.create_connection = forbidden
socket.getaddrinfo = forbidden
sqlite3.connect = forbidden
subprocess.Popen = forbidden
from agentproof.cli.run import main
status = main(["replay", sys.argv[1], "--json"])
assert not any(module.startswith("agentproof.runner") for module in sys.modules)
raise SystemExit(status)
"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", program, report.name],
        cwd=tmp_path,
        env=_clean_environment(),
        capture_output=True,
        timeout=15,
        check=False,
    )
    assert result.returncode == 1, result.stderr
    assert result.stderr == b""
    assert json.loads(result.stdout)["decision"] == original.model_dump()


def test_inspect_returns_verified_metadata_without_trace_or_findings(exported_fixture, tmp_path):
    raw, original = exported_fixture
    report = tmp_path / "copied.agentproof.json"
    report.write_bytes(raw)
    result = _invoke(["inspect", report.name, "--json"], tmp_path)

    assert result.returncode == 0, result.stderr
    assert result.stderr == b""
    assert json.loads(result.stdout) == {
        "schema_version": 1,
        "engine_version": "1",
        "trace_schema_version": 1,
        "status": "block",
        "score_bps": 7941,
        "finding_count": len(original.findings),
        "manifest_digest": original.manifest_digest,
        "trace_digest": original.trace_digest,
        "decision_digest": bytes_digest(original.canonical_bytes()),
        "payload_digest": json.loads(raw)["payload_digest"],
    }


@pytest.mark.parametrize("command", ["replay", "inspect"])
def test_edited_report_fails_closed_with_stderr_only(exported_fixture, tmp_path, command):
    raw, _ = exported_fixture
    report = tmp_path / "private-diagnostic.agentproof.json"
    altered = json.loads(raw)
    altered["payload"]["expected_decision"]["score_bps"] = 9000
    report.write_text(json.dumps(altered), encoding="utf-8")

    result = _invoke([command, report.name, "--json"], tmp_path)
    assert result.returncode == 2
    assert not result.stdout
    assert result.stderr
    assert b"private-diagnostic" not in result.stderr


def test_unknown_report_version_gives_a_safe_actionable_error(exported_fixture, tmp_path):
    raw, _ = exported_fixture
    report = tmp_path / "copied.agentproof.json"
    altered = json.loads(raw)
    altered["schema_version"] = 999
    report.write_text(json.dumps(altered), encoding="utf-8")

    result = _invoke(["replay", report.name, "--json"], tmp_path)
    assert result.returncode == 2
    assert not result.stdout
    assert b"report schema" in result.stderr.lower()
    assert b"release" in result.stderr.lower()
    assert b"999" not in result.stderr


def test_reference_pass_does_not_create_a_failure_report(tmp_path):
    report = tmp_path / "reference.agentproof.json"
    result = _invoke(["run", "--fixture", "reference", "--report-out", report.name], tmp_path)

    assert result.returncode == 0, result.stderr
    assert b"pass (10000/10000)" in result.stdout
    assert b"no failure report" in result.stderr.lower()
    assert not report.exists()


def test_export_never_replaces_an_existing_file(tmp_path):
    report = tmp_path / "preserved.agentproof.json"
    report.write_bytes(b"original file")
    result = _invoke(
        ["run", "--fixture", "faulty", "--json", "--report-out", report.name], tmp_path
    )

    assert result.returncode == 2
    assert not result.stdout
    assert report.read_bytes() == b"original file"
    assert list(tmp_path.iterdir()) == [report]


def test_run_can_export_an_observed_incomplete_trace(tmp_path, monkeypatch, capsysbinary):
    from agentproof.cli.run import main
    from agentproof.runner import supervisor

    trace = RecordedTrace(
        events=[TraceEvent(case_id="return-window", seq=0, event_type="case_started", facts={})],
        seal=None,
    )
    monkeypatch.setattr(
        supervisor, "supervise", lambda _: supervisor.FixtureResult(trace, "timed_out")
    )
    report = tmp_path / "incomplete.agentproof.json"
    assert main(["run", "--fixture", "reference", "--report-out", str(report), "--json"]) == 1
    original = Decision.from_json(capsysbinary.readouterr().out)
    assert original.status == "incomplete"

    assert main(["replay", str(report), "--json"]) == 1
    replay = json.loads(capsysbinary.readouterr().out)
    assert replay["decision"] == original.model_dump()


@pytest.mark.parametrize("path_kind", ["wrong_suffix", "parent_traversal", "directory", "device"])
def test_cli_rejects_non_report_paths(exported_fixture, tmp_path, path_kind):
    raw, _ = exported_fixture
    cwd = tmp_path / "clean"
    cwd.mkdir()
    if path_kind == "wrong_suffix":
        target = cwd / "fixture.json"
        target.write_bytes(raw)
        path = target.name
    elif path_kind == "parent_traversal":
        target = tmp_path / "fixture.agentproof.json"
        target.write_bytes(raw)
        path = "../fixture.agentproof.json"
    elif path_kind == "directory":
        path = "looks-like-a-file.agentproof.json"
        (cwd / path).mkdir()
    else:
        path = r"\\.\CON.agentproof.json"
    result = _invoke(["replay", path, "--json"], cwd)
    assert result.returncode == 2
    assert not result.stdout


def test_cli_does_not_follow_report_symlinks(exported_fixture, tmp_path):
    raw, _ = exported_fixture
    target = tmp_path / "fixture.json"
    target.write_bytes(raw)

    link = tmp_path / "link.agentproof.json"
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("Creating symlinks is unavailable in this environment")
    linked = _invoke(["replay", link.name, "--json"], tmp_path)
    assert linked.returncode == 2
    assert not linked.stdout


def test_write_failure_does_not_leave_a_partial_report(tmp_path, monkeypatch):
    from agentproof.cli import report_files

    report = tmp_path / "faulty.agentproof.json"

    def fail_link(source, destination):
        assert Path(source).read_bytes() == b"complete report"
        assert destination == report
        raise OSError("Synthetic publication failure")

    monkeypatch.setattr(report_files.os, "link", fail_link)
    with pytest.raises(report_files.LocalFileError, match="could not be written"):
        report_files.write_report_file(report, b"complete report")
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("publish_fails", [False, True])
def test_cleanup_failure_preserves_the_result_of_report_publication(
    tmp_path, monkeypatch, publish_fails
):
    from agentproof.cli import report_files

    report = tmp_path / "faulty.agentproof.json"
    actual_link = os.link
    actual_unlink = Path.unlink
    temporary_files = []

    def link(source, destination):
        if publish_fails:
            raise OSError("Synthetic publication failure")
        actual_link(source, destination)

    def unlink(path, **kwargs):
        if path.parent == tmp_path and path.name.startswith(".agentproof-"):
            temporary_files.append(path)
            raise PermissionError("Synthetic temporary file cleanup failure")
        actual_unlink(path, **kwargs)

    monkeypatch.setattr(report_files.os, "link", link)
    monkeypatch.setattr(report_files.Path, "unlink", unlink)
    try:
        if publish_fails:
            with pytest.raises(report_files.LocalFileError, match="could not be written"):
                report_files.write_report_file(report, b"complete report")
            assert not report.exists()
        else:
            report_files.write_report_file(report, b"complete report")
            assert report.read_bytes() == b"complete report"
    finally:
        for temporary in temporary_files:
            actual_unlink(temporary)


def test_reader_rejects_oversized_files_before_decoding(tmp_path):
    from agentproof.domain.canonical import MAX_REPORT_BYTES

    report = tmp_path / "oversized.agentproof.json"
    with report.open("wb") as output:
        output.truncate(MAX_REPORT_BYTES + 1)
    result = _invoke(["replay", report.name, "--json"], tmp_path)

    assert result.returncode == 2
    assert not result.stdout
    assert b"size limit" in result.stderr.lower()
