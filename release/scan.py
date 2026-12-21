"""Emit counts and identifiers only. Never publish raw scanner reports or secret matches."""

import json
import sys
from collections import Counter
from pathlib import Path


def assess(report: Path) -> bool:
    scan = json.loads(report.read_bytes())
    results = scan["Results"]
    family = scan["Metadata"]["OS"]
    if family["Family"] != "alpine" or family.get("EOSL"):
        raise ValueError("Unsupported runtime base")
    required = {
        "alpine": {"musl", "libstdc++", "libgcc"},
        "python-pkg": {"fastapi", "uvicorn"},
        "node-pkg": {"next", "react"},
    }
    for kind, names in required.items():
        detected = {
            p["Name"]
            for r in results
            if r.get("Type") == kind
            for p in r.get("Packages", [])
            if p.get("Version")
        }
        if not names <= detected:
            raise ValueError(f"Missing {kind} inventory")
    secrets = sum(len(item.get("Secrets", [])) for item in results)
    findings = [v for item in results for v in item.get("Vulnerabilities", [])]
    print(
        report.name,
        family["Name"],
        "secret matches",
        secrets,
        "vulnerabilities",
        dict(Counter(v["Severity"] for v in findings)),
    )
    for v in findings:
        if v["Severity"] in {"HIGH", "CRITICAL"}:
            print(
                v["Severity"], v["VulnerabilityID"], v["PkgName"], v.get("FixedVersion", "unfixed")
            )
    return secrets == 0 and all(v["Severity"] not in {"HIGH", "CRITICAL"} for v in findings)


if __name__ == "__main__":
    if len(sys.argv) != 3 or not all([assess(Path(arg)) for arg in sys.argv[1:]]):
        sys.exit("Container security review required")
