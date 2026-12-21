"""Simulated Actions inputs for unit tests only."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from ci import report, reproduce, suite
from ci.controls import EXPECTED

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = yaml.safe_load((ROOT / ".github/workflows/quality.yml").read_bytes())


@pytest.fixture
def needs():
    result = {}
    for job, steps in report.JOBS.items():
        outputs = dict.fromkeys(steps, "success")
        for key in set(steps) & report.SUITES:
            data = {"passed": 12, "failed": 0, "skipped": 1, "missing_controls": 0}
            if key == "pytest":
                data.update(lines_total=20, lines_covered=17, branches_total=5, branches_covered=3)
            outputs[key + "_data"] = json.dumps(data)
        result[job] = {"result": "success", "outputs": outputs}
    digest = EXPECTED["faulty"]["digest"]
    result["python"]["outputs"]["controls"] = json.dumps(
        {
            **EXPECTED,
            "tamper_rejected": True,
            "isolated": True,
            "recorded_matches": 1,
            "original_digest": digest,
            "replay_digest": digest,
        }
    )
    return result


@pytest.fixture
def env(needs):
    return {
        "GITHUB_SHA": "a" * 40,
        "SOURCE_SHA": "b" * 40,
        "GITHUB_RUN_ID": "101",
        "GITHUB_RUN_ATTEMPT": "1",
        "NEEDS_JSON": json.dumps(needs),
    }


def test_report_is_commit_bound_and_retry_cannot_overwrite(tmp_path, env):
    first = report.build(env, env["GITHUB_SHA"])
    assert first["status"] == "passed"
    assert first["source_sha"] != first["tested_sha"]
    assert "80.00%" in report.markdown(first)
    assert first["tests"]["windows"]["skipped"] == 1
    destination = tmp_path / "first"
    report.publish(first, destination)
    with pytest.raises(FileExistsError):
        report.publish(first, destination)
    retry = report.build({**env, "GITHUB_RUN_ATTEMPT": "2"}, env["GITHUB_SHA"])
    assert {**first, "attempt": "2"} == retry
    assert json.loads((destination / "quality.json").read_text(encoding="utf-8")) == first
    with pytest.raises(ValueError):
        report.build(env, env["SOURCE_SHA"])


@pytest.mark.parametrize("key", ["GITHUB_SHA", "SOURCE_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"])
def test_identity_rejects_missing_or_injected_values(env, key):
    checkout = env["GITHUB_SHA"]
    del env[key]
    with pytest.raises(ValueError):
        report.build(env, checkout)
    env[key] = "123\nprivate-marker"
    with pytest.raises(ValueError):
        report.build(env, checkout)


def test_failed_install_partial_results_and_recovery(needs):
    before = report.aggregate(needs)
    frontend = needs["frontend"]
    needs["frontend"] = {
        "result": "failure",
        "outputs": {"frontend_install": "failure", "build": "skipped"},
    }
    failed = report.aggregate(needs)
    assert failed["status"] == "failed"
    assert failed["steps"]["build"] == "skipped"
    assert failed["steps"]["playwright"] == "not_executed"
    assert "vitest" not in failed["tests"]
    assert failed["tests"]["pytest"] == before["tests"]["pytest"]
    needs["frontend"] = frontend
    assert report.aggregate(needs) == before
    del needs["secret-scan"]
    assert report.aggregate(needs)["status"] == "blocked"


@pytest.mark.parametrize("name", ["pytest_data", "controls", "reproduce", "pytest"])
def test_successful_job_cannot_mask_missing_or_invalid_evidence(needs, name):
    outputs = needs["python"]["outputs"]
    del outputs[name]
    assert report.aggregate(needs)["status"] == "blocked"
    outputs[name] = '{"unknown":"private-marker"}'
    result = report.aggregate(needs)
    assert result["status"] == "blocked"
    assert "private-marker" not in json.dumps(result)


@pytest.mark.parametrize(
    "field,value",
    [
        ("tamper_rejected", False),
        ("isolated", False),
        ("recorded_matches", 0),
        ("replay_digest", "sha256:" + "0" * 64),
        ("original_digest", "invalid"),
    ],
)
def test_unverified_replay_cannot_pass(needs, field, value):
    outputs = needs["python"]["outputs"]
    outputs["controls"] = json.dumps({**json.loads(outputs["controls"]), field: value})
    result = report.aggregate(needs)
    assert result["steps"]["reproduce"] == "blocked"
    assert result["reproducibility"] is None


def test_invalid_coverage_and_failed_tests_cannot_pass(needs):
    outputs = needs["python"]["outputs"]
    data = json.loads(outputs["pytest_data"])
    for invalid in [{"passed": True}, {"branches_total": 0}, {"lines_covered": 21}, {"failed": -1}]:
        outputs["pytest_data"] = json.dumps({**data, **invalid})
        assert report.aggregate(needs)["status"] == "blocked"
    for field in ("failed", "missing_controls"):
        outputs["pytest_data"] = json.dumps({**data, field: 1})
        assert report.aggregate(needs)["status"] == "failed"


def test_timeout_remains_nonpassing(monkeypatch, needs, tmp_path):
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])

    monkeypatch.setattr(subprocess, "run", timeout)
    with pytest.raises(subprocess.TimeoutExpired):
        reproduce.invoke(tmp_path, ["not-executed"], 0, [])
    needs["frontend"]["result"] = "failure"
    needs["frontend"]["outputs"]["playwright"] = "cancelled"
    result = report.aggregate(needs)
    assert result["status"] == "failed" and result["steps"]["playwright"] == "blocked"
    assert "playwright" not in result["tests"]


@pytest.mark.parametrize("code,expected", [(17, 17), (0, 1)])
def test_no_results_never_fall_back_to_success(tmp_path, monkeypatch, code, expected):
    def unavailable(*args, **kwargs):
        return subprocess.CompletedProcess(args[0], code)

    monkeypatch.setattr(subprocess, "run", unavailable)
    assert suite.run("vitest", tmp_path, tmp_path / "reports") == expected


def test_export_strips_untrusted_case_names_and_diagnostics(tmp_path, capsys):
    original = tmp_path / "input.xml"
    original.write_text(
        '<testsuites><testsuite tests="3"><testcase name="private-marker"/>'
        '<testcase name="b"><failure message="private-marker"/></testcase>'
        '<testcase name="c"><skipped/></testcase><system-out>private-marker</system-out>'
        "</testsuite></testsuites>",
        encoding="utf-8",
    )
    clean = tmp_path / "output.xml"
    assert suite.test_counts(original, clean, "vitest") == {
        "passed": 1,
        "failed": 1,
        "skipped": 1,
        "missing_controls": 0,
    }
    assert suite.test_counts(original, None, "python")["missing_controls"] > 0
    assert "private-marker" not in clean.read_text()
    assert "private-marker" not in capsys.readouterr().err
    original.write_text(
        '<coverage lines-covered="2" lines-valid="3" branches-covered="1" '
        'branches-valid="2"><source>private-marker</source></coverage>'
    )
    suite.coverage_counts(original, clean)
    assert "private-marker" not in clean.read_text()


def test_workflow_wires_all_dependencies_without_elevated_permissions():
    jobs = WORKFLOW["jobs"]
    assert WORKFLOW["permissions"] == {"contents": "read"}
    assert set(jobs["report"]["needs"]) == set(report.JOBS)
    assert "!cancelled()" in jobs["report"]["if"]
    assert {jobs[j]["name"] for j in report.JOBS} == {
        "Python quality",
        "Dashboard quality",
        "Windows fixture lifecycle",
        "Dependency audit",
        "Secret scan",
    }
    for job, names in report.JOBS.items():
        outputs = jobs[job]["outputs"]
        ids = {step.get("id") for step in jobs[job]["steps"]}
        for key in names:
            assert key in ids and outputs[key] == "${{ steps." + key + ".outcome }}"
            if key in report.SUITES:
                assert outputs[key + "_data"] == "${{ steps." + key + ".outputs.metrics }}"
    for job in jobs.values():
        assert job["timeout-minutes"] > 0 and not job.get("continue-on-error")
        for step in job["steps"]:
            assert not step.get("continue-on-error")
            if "uses" in step:
                assert re.fullmatch(r"[^@]+@[0-9a-f]{40}", step["uses"])
            if step.get("uses", "").startswith("actions/upload-artifact@"):
                assert step["with"]["if-no-files-found"] == "error"
                assert "github.run_attempt" in step["with"]["name"]
                assert "github.run_id" in step["with"]["name"]


def test_pr_cancellation_cannot_displace_main_or_another_pr():
    concurrency = WORKFLOW["concurrency"]
    assert concurrency["cancel-in-progress"] == "${{ github.event_name == 'pull_request' }}"
    assert "github.event_name" in concurrency["group"]
    assert "github.event.pull_request.number || github.run_id" in concurrency["group"]


def test_duplicate_fields_never_confirm_a_result(needs, env):
    needs["frontend"]["outputs"]["vitest_data"] = (
        '{"failed":1,"passed":1,"skipped":0,"failed":0,"missing_controls":0}'
    )
    outputs = needs["python"]["outputs"]
    outputs["controls"] = '{"isolated":false,' + outputs["controls"][1:]
    result = report.aggregate(needs)
    assert result["steps"]["vitest"] == result["steps"]["reproduce"] == "blocked"
    with pytest.raises(ValueError):
        report.build(
            {**env, "NEEDS_JSON": '{"python":{},' + env["NEEDS_JSON"][1:]}, env["GITHUB_SHA"]
        )


@pytest.mark.parametrize("field", ["failures", "errors", "skipped"])
def test_conflicting_junit_totals_fail(tmp_path, field):
    original = tmp_path / "test.xml"
    original.write_text(f'<testsuite tests="1" {field}="1"><testcase name="a"/></testsuite>')
    with pytest.raises(ValueError):
        suite.test_counts(original, None, "vitest")


@pytest.mark.parametrize("step,expected", [("success", "blocked"), ("failure", "failed")])
def test_missing_coverage_preserves_counts(needs, env, step, expected):
    outputs = needs["python"]["outputs"]
    outputs["pytest"] = step
    outputs["pytest_data"] = '{"passed":12,"failed":0,"skipped":2,"missing_controls":0}'
    result = report.build({**env, "NEEDS_JSON": json.dumps(needs)}, env["GITHUB_SHA"])
    assert result["status"] == expected and result["tests"]["pytest"]["passed"] == 12
    assert "Coverage unavailable" in report.markdown(result)


def test_report_command_fails_closed_and_keeps_diagnostics(tmp_path, env, needs):
    # A simulated failed install must block any later release consumer.
    checkout = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    needs["python"] = {"result": "failure", "outputs": {"install": "failure", "pytest": "skipped"}}
    summary = tmp_path / "summary.md"
    environment = {
        **os.environ,
        **env,
        "GITHUB_SHA": checkout,
        "NEEDS_JSON": json.dumps(needs),
        "RUNNER_TEMP": str(tmp_path),
        "GITHUB_STEP_SUMMARY": str(summary),
    }
    result = subprocess.run(
        [sys.executable, "-m", "ci.report"],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        timeout=10,
        check=False,
    )
    assert result.returncode == 1
    diagnostic = json.loads((tmp_path / "quality" / "quality.json").read_text(encoding="utf-8"))
    assert diagnostic["status"] == "failed" and diagnostic["reproducibility"] is None
    assert diagnostic["steps"]["pytest"] == "skipped"
    assert summary.read_text(encoding="utf-8") == report.markdown(diagnostic)


def test_documentation_points_to_tracked_files():
    files = set(subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).splitlines())
    for name in sorted(files):
        if not name.endswith(".md"):
            continue
        document = ROOT / name
        for link in re.findall(r"\]\(([^)]+)\)", document.read_text(encoding="utf-8")):
            target = link.partition("#")[0]
            if not target or "://" in target or target.startswith("mailto:"):
                continue
            path = (document.parent / target).resolve().relative_to(ROOT).as_posix()
            assert path in files or any(item.startswith(path + "/") for item in files), name
