"""Check the installed CLI. Publish only validated, bounded observations."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from agentproof.cli.regress import RegressionResult
from agentproof.domain.bundle import ReplayResult
from agentproof.domain.canonical import bytes_digest
from agentproof.domain.contracts import Decision

from .controls import EXPECTED

ROOT = Path(__file__).resolve().parents[1]
CLI = Path(sys.executable).with_name("agentproof.exe" if os.name == "nt" else "agentproof")


def check(condition: bool) -> None:
    if not condition:
        raise ValueError("Release control failed")


def invoke(work: Path, args: list[str], expected: int, prefix: list[str]) -> bytes:
    env = {
        k: v for k, v in os.environ.items() if k.upper() in {"PATH", "SYSTEMROOT", "TEMP", "TMP"}
    }
    env["HOME"] = str(work)
    result = subprocess.run(
        [*prefix, *args], cwd=work, env=env, timeout=75, capture_output=True, check=False
    )
    check(result.returncode == expected)
    if expected == 2:
        check(
            not result.stdout
            and result.stderr.strip() == b"Report structure or integrity checks failed."
        )
    else:
        check(not result.stderr)
    return result.stdout


def profile(work: Path, name: str) -> tuple[Decision, dict[str, object]]:
    args = [str(CLI), "run", "--fixture", name, "--json"]
    if name == "faulty":
        args.extend(["--report-out", "generated.agentproof.json"])
    raw = invoke(work, args, int(name == "faulty"), [])
    decision = Decision.from_json(raw)
    check(raw == decision.canonical_bytes() + b"\n")
    observed: dict[str, object] = {
        "verdict": decision.status,
        "score_bps": decision.score_bps,
        "findings": len(decision.findings),
        "nonpassing": sum(item.outcome != "pass" for item in decision.findings),
        "digest": bytes_digest(decision.canonical_bytes()),
    }
    check(observed == EXPECTED[name])
    return decision, observed


def verify(work: Path, isolate: bool) -> dict[str, object]:
    _, reference = profile(work, "reference")
    original, faulty = profile(work, "faulty")
    prefix: list[str] = []
    if isolate:
        if sys.platform != "linux":
            raise ValueError("Network namespace verification requires Linux")
        prefix = [
            "sudo",
            "-n",
            "unshare",
            "--net",
            "--setgid",
            str(os.getgid()),
            "--setuid",
            str(os.getuid()),
            "--",
            "env",
            "-i",
            f"HOME={work}",
            "PATH=/usr/bin:/bin",
        ]
        probe = "import socket; print([name for _,name in socket.if_nameindex()])"
        check(invoke(work, [sys.executable, "-I", "-c", probe], 0, prefix).strip() == b"['lo']")

    report = "generated.agentproof.json"
    replay = ReplayResult.from_json(invoke(work, [str(CLI), "replay", report, "--json"], 1, prefix))
    check(replay.decision.canonical_bytes() == original.canonical_bytes())
    check(replay.original_decision_digest == replay.reproduced_decision_digest == faulty["digest"])

    edited = json.loads((work / report).read_bytes())
    edited["payload"]["expected_decision"]["score_bps"] = 1
    (work / "edited.agentproof.json").write_text(json.dumps(edited), encoding="utf-8")
    invoke(work, [str(CLI), "replay", "edited.agentproof.json", "--json"], 2, prefix)
    suite = str(ROOT / "tests/fixtures/recorded")
    saved = RegressionResult.from_json(
        invoke(work, [str(CLI), "regress", suite, "--json"], 0, prefix)
    )
    check(saved.status == "pass" and saved.checked == saved.matched and not saved.failures)
    return {
        "reference": reference,
        "faulty": faulty,
        "replay_digest": replay.reproduced_decision_digest,
        "original_digest": replay.original_decision_digest,
        "tamper_rejected": True,
        "recorded_matches": saved.matched,
        "isolated": isolate,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--isolate", action="store_true", help="Linux CI network namespace")
    args = parser.parse_args()
    scratch = ROOT / ".artifacts"
    scratch.mkdir(exist_ok=True)
    try:
        with TemporaryDirectory(dir=scratch) as directory:
            results = verify(Path(directory), args.isolate)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        print("Fixture, isolated replay or recorded regression failed.", file=sys.stderr)
        return 1
    print(json.dumps(results, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
