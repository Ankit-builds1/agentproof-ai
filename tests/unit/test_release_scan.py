"""A missing runtime inventory must never turn into a passing container scan."""

import json
from pathlib import Path

import pytest

from release.scan import assess


def test_scan_requires_each_runtime_and_rejects_issues(tmp_path: Path) -> None:
    report = tmp_path / "scan.json"
    results = [
        {"Type": kind, "Packages": [{"Name": n, "Version": "1"} for n in names]}
        for kind, names in (
            ("alpine", ["musl", "libstdc++", "libgcc"]),
            ("python-pkg", ["fastapi", "uvicorn"]),
            ("node-pkg", ["next", "react"]),
        )
    ]

    def check(rows: list[dict[str, object]]) -> bool:
        report.write_text(
            json.dumps({"Metadata": {"OS": {"Family": "alpine", "Name": "3.25"}}, "Results": rows})
        )
        return assess(report)

    assert check(results)
    for i in range(len(results)):
        with pytest.raises(ValueError, match="inventory"):
            check(results[:i] + results[i + 1 :])
    assert not check([*results, {"Secrets": [{"RuleID": "test"}]}])
    assert not check(
        [
            *results,
            {
                "Vulnerabilities": [
                    {"Severity": "HIGH", "PkgName": "synthetic", "VulnerabilityID": "test"}
                ]
            },
        ]
    )
