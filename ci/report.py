"""Build an allowlisted summary from direct dependencies of the Quality report job."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from .controls import EXPECTED

JOBS = {
    "python": ("install", "lint", "types", "openapi", "migrations", "reproduce", "pytest"),
    "windows-runner": ("windows_install", "windows"),
    "frontend": (
        "frontend_install",
        "npm_audit",
        "typecheck",
        "vitest",
        "build",
        "chromium",
        "playwright",
    ),
    "dependency-audit": ("pip_audit",),
    "secret-scan": ("gitleaks",),
}
SUITES = {"pytest", "windows", "vitest", "playwright"}
STATES = {"success": "passed", "failure": "failed", "cancelled": "blocked", "skipped": "skipped"}
Report = dict[str, Any]


def unique_fields(pairs: list[tuple[str, Any]]) -> Report:
    values = dict(pairs)
    if len(pairs) != len(values):
        raise ValueError("Ambiguous evidence")
    return values


def status(value: object) -> str:
    return STATES.get(value, "not_executed") if isinstance(value, str) else "not_executed"


def metrics(raw: str, suite: str) -> dict[str, int]:
    parsed = json.loads(raw, object_pairs_hook=unique_fields)
    keys = {"passed", "failed", "skipped", "missing_controls"}
    has_coverage = suite == "pytest" and isinstance(parsed, dict) and set(parsed) != keys
    if has_coverage:
        keys.update({"lines_total", "lines_covered", "branches_total", "branches_covered"})
    if (
        not isinstance(parsed, dict)
        or set(parsed) != keys
        or any(type(x) is not int or not 0 <= x <= 10**8 for x in parsed.values())
    ):
        raise ValueError("Invalid counts")
    if has_coverage:
        for kind in ("lines", "branches"):
            if not parsed[kind + "_total"] or parsed[kind + "_covered"] > parsed[kind + "_total"]:
                raise ValueError("Invalid coverage")
    return {k: parsed[k] for k in sorted(keys)}


def observations(raw: str) -> Report:
    data = json.loads(raw, object_pairs_hook=unique_fields)
    if not isinstance(data, dict) or type(data.get("recorded_matches")) is not int:
        raise ValueError("Missing controls")
    count = data["recorded_matches"]
    digest = EXPECTED["faulty"]["digest"]
    expected = {
        **EXPECTED,
        "original_digest": digest,
        "replay_digest": digest,
        "tamper_rejected": True,
        "isolated": True,
        "recorded_matches": count,
    }
    if not 1 <= count <= 10000 or json.dumps(data, sort_keys=True) != json.dumps(
        expected, sort_keys=True
    ):
        raise ValueError("Invalid controls")
    return data


def aggregate(needs: Report) -> Report:
    jobs: dict[str, str] = {}
    steps: dict[str, str] = {}
    counts: Report = {}
    controls = None
    for job, names in JOBS.items():
        entry = needs.get(job)
        if not isinstance(entry, dict):
            entry = {}
        jobs[job] = status(entry.get("result"))
        outputs = entry.get("outputs")
        if not isinstance(outputs, dict):
            outputs = {}
        for name in names:
            steps[name] = status(outputs.get(name))
            if steps[name] not in ("passed", "failed"):
                continue
            try:
                if name in SUITES:
                    data = metrics(outputs.get(name + "_data", ""), name)
                    counts[name] = data
                    if data["failed"] or data["missing_controls"] or not data["passed"]:
                        steps[name] = "failed"
                    elif name == "pytest" and "lines_total" not in data and steps[name] == "passed":
                        steps[name] = "blocked"
                elif name == "reproduce" and steps[name] == "passed":
                    controls = observations(outputs.get("controls", ""))
            except (TypeError, ValueError, RecursionError):
                if steps[name] == "passed":
                    steps[name] = "blocked"
    states = {*jobs.values(), *steps.values()}
    overall = "failed" if "failed" in states else "passed" if states == {"passed"} else "blocked"
    return {
        "status": overall,
        "jobs": jobs,
        "steps": steps,
        "tests": counts,
        "reproducibility": controls,
    }


def build(env: dict[str, str], checkout: str) -> Report:
    identity = {}
    for key, pattern in {
        "GITHUB_SHA": "[0-9a-f]{40}",
        "SOURCE_SHA": "[0-9a-f]{40}",
        "GITHUB_RUN_ID": "[1-9][0-9]{0,19}",
        "GITHUB_RUN_ATTEMPT": "[1-9][0-9]{0,9}",
    }.items():
        if not re.fullmatch(pattern, env.get(key, "")):
            raise ValueError("Invalid run identity")
        identity[key] = env[key]
    if checkout != identity["GITHUB_SHA"]:
        raise ValueError("Checkout mismatch")
    needs = json.loads(env.get("NEEDS_JSON", "{}"), object_pairs_hook=unique_fields)
    if not isinstance(needs, dict):
        raise ValueError("Invalid job results")
    return {
        "schema_version": 1,
        "tested_sha": checkout,
        "source_sha": identity["SOURCE_SHA"],
        "run_id": identity["GITHUB_RUN_ID"],
        "attempt": identity["GITHUB_RUN_ATTEMPT"],
        **aggregate(needs),
    }


def markdown(report: Report) -> str:
    lines = [
        f"# AgentProof quality · {report['status']}",
        f"Tested commit {report['tested_sha']}  ",
        f"Source commit {report['source_sha']}  ",
        f"Run {report['run_id']} · attempt {report['attempt']}",
        "",
        "| Job | Result | Step outcomes |",
        "| --- | --- | --- |",
    ]
    for job, steps in JOBS.items():
        detail = ", ".join(f"{key} {report['steps'][key]}" for key in steps)
        lines.append(f"| {job} | {report['jobs'][job]} | {detail} |")
    lines.extend(
        [
            "",
            "| Suite | Passed | Failed | Skipped | Missing controls |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
    )
    for name, data in report["tests"].items():
        lines.append(
            f"| {name} | {data['passed']} | {data['failed']} | {data['skipped']} "
            f"| {data['missing_controls']} |"
        )
    coverage = report["tests"].get("pytest")
    if coverage and "lines_total" in coverage:
        covered = coverage["lines_covered"] + coverage["branches_covered"]
        total = coverage["lines_total"] + coverage["branches_total"]
        lines.extend(
            [
                "",
                f"Python coverage {covered / total:.2%} combined. "
                f"Lines {coverage['lines_covered']}/{coverage['lines_total']}, "
                f"branches {coverage['branches_covered']}/{coverage['branches_total']}.",
            ]
        )
    else:
        lines.extend(["", "Coverage unavailable."])
    observations = report["reproducibility"]
    if observations:
        for name in EXPECTED:
            row = observations[name]
            lines.extend(
                [
                    "",
                    f"**{name}** {row['verdict']} · {row['score_bps'] / 100:.2f}% · "
                    f"{row['nonpassing']} of {row['findings']} non-passing · {row['digest']}",
                ]
            )
        lines.extend(
            [
                "",
                f"Isolated replay matched {observations['replay_digest']}. "
                f"Tamper rejected. Recorded matches {observations['recorded_matches']}.",
            ]
        )
    else:
        lines.extend(["", "Verified fixture and replay results unavailable."])
    return "\n".join(lines) + "\n"


def publish(report: Report, directory: Path) -> None:
    directory.mkdir(exist_ok=False)
    (directory / "quality.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (directory / "quality.md").write_text(markdown(report), encoding="utf-8")


def main() -> int:
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    report = build(dict(os.environ), sha)
    publish(report, Path(os.environ["RUNNER_TEMP"]) / "quality")
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as stream:
        stream.write(markdown(report))
    print(f"Quality status {report['status']}")
    return int(report["status"] != "passed")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, ValueError, OSError, RecursionError, subprocess.SubprocessError):
        sys.exit("Quality report blocked by invalid identity, job data or filesystem.")
