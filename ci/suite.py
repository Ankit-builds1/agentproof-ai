"""Run one test suite and export allowlisted numeric evidence, even on test failure."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {
    "python": {
        "test_installed_cli_runs_the_eight_case_gate[reference-0-pass]",
        "test_installed_cli_runs_the_eight_case_gate[faulty-1-block]",
        "test_replay_and_inspection_verify_report_without_creating_a_run",
        "test_dashboard_evidence_rejects_dangling_references_and_corrupt_events",
        "test_openapi_matches_http_surface_and_owner_boundary",
    },
    "playwright": {
        "investigates two real runs and replays the exported failure without changing history"
    },
}
WINDOWS = (
    "tests/unit/test_trace.py",
    "tests/integration/test_ap02_execution.py",
    "tests/integration/test_migrations.py",
    "tests/integration/test_ap03_fixtures.py",
    "tests/integration/test_ap03_cli.py",
    "tests/integration/test_replay_cli.py",
    "tests/integration/test_ap05_service.py",
    "tests/integration/test_run_api.py",
)


def validate_totals(group: ET.Element) -> None:
    cases = list(group.iter("testcase"))
    expected = {
        "tests": len(cases),
        "failures": sum(c.find("failure") is not None for c in cases),
        "errors": sum(c.find("error") is not None for c in cases),
        "skipped": sum(c.find("skipped") is not None for c in cases),
    }
    for key, count in expected.items():
        if key in group.attrib and int(group.attrib[key]) != count:
            raise ValueError("Contradictory JUnit totals")


def test_counts(path: Path, destination: Path | None, suite: str) -> dict[str, int]:
    tree = ET.parse(path)
    if tree.getroot().tag == "testsuites":
        validate_totals(tree.getroot())
    for group in tree.iter("testsuite"):
        validate_totals(group)
    counts = {"passed": 0, "failed": 0, "skipped": 0}
    clean = ET.Element("testsuite", name="pytest")
    passed = set()
    for case in tree.iter("testcase"):
        # Avoid echoing parameters, exception messages, stdout or machine details.
        key = case.get("classname", "") + "::" + case.attrib["name"]
        tag = hashlib.sha256(key.encode()).hexdigest()[:16]
        item = ET.SubElement(clean, "testcase", name=tag)
        if case.find("failure") is not None or case.find("error") is not None:
            counts["failed"] += 1
            print(f"Failed test identifier {tag}", file=sys.stderr)
            ET.SubElement(item, "failure")
        elif case.find("skipped") is not None:
            counts["skipped"] += 1
            ET.SubElement(item, "skipped")
        else:
            counts["passed"] += 1
            passed.add(case.attrib["name"])
    total = sum(counts.values())
    if not total or sum(int(s.attrib["tests"]) for s in tree.iter("testsuite")) != total:
        raise ValueError("Missing or inconsistent test results")
    if destination:
        clean.attrib.update(
            tests=str(total),
            failures=str(counts["failed"]),
            skipped=str(counts["skipped"]),
            errors="0",
        )
        ET.ElementTree(clean).write(destination, encoding="utf-8", xml_declaration=True)
    counts["missing_controls"] = len(REQUIRED.get(suite, set()) - passed)
    return counts


def coverage_counts(path: Path, destination: Path) -> dict[str, int]:
    root = ET.parse(path).getroot()
    clean = ET.Element("coverage")
    result = {}
    for kind in ("lines", "branches"):
        valid, covered = (int(root.attrib[f"{kind}-{key}"]) for key in ("valid", "covered"))
        if not 0 <= covered <= valid or not valid:
            raise ValueError("Invalid coverage")
        clean.set(f"{kind}-valid", str(valid))
        clean.set(f"{kind}-covered", str(covered))
        clean.set("line-rate" if kind == "lines" else "branch-rate", str(covered / valid))
        result[kind + "_total"] = valid
        result[kind + "_covered"] = covered
    ET.ElementTree(clean).write(destination, encoding="utf-8", xml_declaration=True)
    return result


def run(name: str, work: Path, destination: Path) -> int:
    junit = work / "junit.xml"
    coverage = work / "coverage.xml"
    env = os.environ.copy()
    directory = ROOT
    if name in ("python", "windows"):
        args = [
            sys.executable,
            "-m",
            "pytest",
            "--tb=no",
            "--show-capture=no",
            "-rN",
            "-o",
            "junit_logging=no",
            f"--junitxml={junit}",
        ]
        if name == "windows":
            args.extend(WINDOWS)
        else:
            args.extend(
                [
                    "--cov=agentproof",
                    "--cov-branch",
                    "--cov-report=term-missing",
                    f"--cov-report=xml:{coverage}",
                ]
            )
    else:
        directory /= "frontend"
        npm = "npm.cmd" if os.name == "nt" else "npm"
        if name == "vitest":
            args = [npm, "test", "--", "--reporter=junit", f"--outputFile={junit}"]
        elif name == "playwright":
            env["PLAYWRIGHT_JUNIT_OUTPUT_FILE"] = str(junit)
            args = [npm, "run", "test:e2e", "--", "--reporter=junit"]
        else:
            raise ValueError("Unknown suite")

    # The Actions step deadline covers the whole process tree.
    process = subprocess.run(
        args,
        cwd=directory,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    if not junit.is_file():
        print("No test results produced. Reproduce the suite locally.", file=sys.stderr)
        return process.returncode or 1
    if name == "python":
        destination.mkdir()
    data = test_counts(junit, destination / "junit.xml" if name == "python" else None, name)
    if name == "python" and coverage.is_file():
        data.update(coverage_counts(coverage, destination / "coverage.xml"))
    payload = json.dumps(data, separators=(",", ":"))
    print(f"{name} {payload}")
    if "GITHUB_OUTPUT" in os.environ:
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
            stream.write(f"metrics={payload}\n")
    if process.returncode:
        return process.returncode
    return int(
        bool(
            data["failed"]
            or data["missing_controls"]
            or not data["passed"]
            or (name == "python" and "lines_total" not in data)
        )
    )


def main() -> int:
    scratch = Path(os.environ["RUNNER_TEMP"])
    with TemporaryDirectory(dir=scratch) as directory:
        return run(sys.argv[1], Path(directory), scratch / "quality-reports")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, ET.ParseError):
        sys.exit("Invalid test evidence or runner configuration.")
