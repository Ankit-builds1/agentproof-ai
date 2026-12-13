"""Replay and inspect a local report without the fixture runner."""

import sys
from pathlib import Path

from agentproof.cli.report_files import LocalFileError, read_report_file
from agentproof.domain.bundle import (
    ReplayMismatch,
    UnsupportedEvaluatorVersion,
    UnsupportedReportVersion,
    UnsupportedTraceVersion,
    replay_report,
)
from agentproof.domain.canonical import canonical_bytes
from agentproof.domain.errors import InvalidInput


def run_report_command(path: Path, *, inspect_only: bool, as_json: bool) -> int:
    try:
        result = replay_report(read_report_file(path))
        decision = result.decision
        if inspect_only:
            metadata = {
                "schema_version": result.schema_version,
                "engine_version": result.engine_version,
                "trace_schema_version": result.trace_schema_version,
                "status": decision.status,
                "score_bps": decision.score_bps,
                "finding_count": len(decision.findings),
                "manifest_digest": decision.manifest_digest,
                "trace_digest": decision.trace_digest,
                "decision_digest": result.reproduced_decision_digest,
                "payload_digest": result.payload_digest,
            }
            if as_json:
                sys.stdout.buffer.write(canonical_bytes(metadata) + b"\n")
            else:
                print(
                    f"Verified report schema {result.schema_version}, "
                    f"engine {result.engine_version}."
                )
                print(f"{decision.status}, {len(decision.findings)} findings")
                print(f"Decision digest {result.reproduced_decision_digest}")
            return 0

        if as_json:
            sys.stdout.buffer.write(result.canonical_bytes() + b"\n")
        else:
            score = "" if decision.score_bps is None else f" ({decision.score_bps}/10000)"
            print(f"Reproduced {decision.status}{score}")
            print(f"Decision digest {result.reproduced_decision_digest}")
        return 0 if decision.status == "pass" else 1
    except LocalFileError as error:
        print(str(error), file=sys.stderr)
    except UnsupportedReportVersion:
        print(
            "Unsupported report schema. Use a release that supports this version.", file=sys.stderr
        )
    except UnsupportedEvaluatorVersion:
        print("Unsupported evaluator version. Use the original runnable release.", file=sys.stderr)
    except UnsupportedTraceVersion:
        print(
            "Unsupported trace schema. Use a release that supports this version.", file=sys.stderr
        )
    except ReplayMismatch:
        print("Recomputed decision differs from the recorded decision.", file=sys.stderr)
    except InvalidInput:
        print("Report structure or integrity checks failed.", file=sys.stderr)
    except (OSError, KeyboardInterrupt):
        print("Report verification could not complete.", file=sys.stderr)
    return 2
