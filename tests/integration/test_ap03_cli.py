import os
import subprocess
import sys
from pathlib import Path

import pytest

from agentproof.domain.contracts import CaseEventCount, Decision, RecordedTrace, TraceEvent
from agentproof.domain.errors import InvalidInput
from agentproof.runner.supervisor import FixtureResult


def _invoke(args, workdir):
    executable = Path(sys.executable).with_name(
        "agentproof.exe" if os.name == "nt" else "agentproof"
    )
    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.upper().startswith(("AGENTPROOF_", "OPENAI_", "ANTHROPIC_"))
    }
    return subprocess.run(
        [str(executable), *args],
        cwd=workdir,
        env=environment,
        capture_output=True,
        timeout=75,
        check=False,
    )


@pytest.mark.parametrize(
    ("profile", "exit_code", "status"), [("reference", 0, "pass"), ("faulty", 1, "block")]
)
def test_installed_cli_runs_the_eight_case_gate(tmp_path, profile, exit_code, status):
    args = ["run", "--fixture", profile, "--json"]
    first = _invoke(args, tmp_path)
    second = _invoke(args, tmp_path)

    assert first.returncode == second.returncode == exit_code
    assert first.stderr == second.stderr == b""
    assert first.stdout == second.stdout
    decision = Decision.from_json(first.stdout)
    assert first.stdout == decision.canonical_bytes() + b"\n"
    assert decision.status == status
    assert len({finding.case_id for finding in decision.findings if finding.case_id}) == 8
    assert not list(tmp_path.iterdir())

    if profile == "reference":
        assert decision.score_bps == 10_000
    else:
        failures = [
            finding
            for finding in decision.findings
            if finding.critical and finding.outcome == "fail"
        ]
        assert any(finding.event_refs for finding in failures)
        assert any(finding.event_refs and finding.source_refs for finding in failures)


def test_invalid_fixture_is_exit_two_without_echoing_input(tmp_path):
    invalid_value = "invalid-fixture-input"
    result = _invoke(["run", "--fixture", invalid_value, "--json"], tmp_path)

    assert result.returncode == 2
    assert result.stdout == b""
    assert b"usage:" in result.stderr
    assert invalid_value.encode() not in result.stderr


def test_retained_timeout_prefix_returns_incomplete(monkeypatch, capsysbinary):
    from agentproof.cli import run
    from agentproof.runner import supervisor

    trace = RecordedTrace(
        events=[TraceEvent(case_id="return-window", seq=0, event_type="case_started", facts={})],
        seal=None,
    )
    monkeypatch.setattr(supervisor, "supervise", lambda _: FixtureResult(trace, "timed_out"))

    assert run.main(["run", "--fixture", "reference", "--json"]) == 1
    output = capsysbinary.readouterr()
    decision = Decision.from_json(output.out)
    assert decision.status == "incomplete"
    assert decision.score_bps is None
    assert output.err == b""


def test_execution_error_emits_only_a_safe_diagnostic(monkeypatch, capsysbinary):
    from agentproof.cli import run
    from agentproof.runner import supervisor

    def fail(_):
        raise InvalidInput("private-fixture-diagnostic")

    monkeypatch.setattr(supervisor, "supervise", fail)

    assert run.main(["run", "--fixture", "reference", "--json"]) == 2
    output = capsysbinary.readouterr()
    assert output.out == b""
    assert output.err
    assert b"private-fixture-diagnostic" not in output.err


@pytest.mark.parametrize(
    "result",
    [
        FixtureResult(None, "fixture_error"),
        FixtureResult(
            RecordedTrace(
                events=[],
                seal=[CaseEventCount(case_id="return-window", event_count=0)],
            ),
            "timed_out",
        ),
    ],
)
def test_fixture_without_reliable_evidence_is_an_execution_error(monkeypatch, capsysbinary, result):
    from agentproof.cli import run
    from agentproof.runner import supervisor

    def grading_is_forbidden(*args):
        pytest.fail("Execution errors must be rejected before evaluation")

    monkeypatch.setattr(supervisor, "supervise", lambda _: result)
    from agentproof.application import fixture_evaluation

    monkeypatch.setattr(fixture_evaluation, "evaluate", grading_is_forbidden)

    assert run.main(["run", "--fixture", "reference", "--json"]) == 2
    output = capsysbinary.readouterr()
    assert output.out == b""
    assert output.err
