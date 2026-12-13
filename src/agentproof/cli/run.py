"""Run the deterministic release gate on a built-in support fixture."""

import argparse
import sys
from collections.abc import Sequence
from typing import Literal, NoReturn, cast

from agentproof.domain.contracts import Decision
from agentproof.domain.errors import InvalidInput
from agentproof.domain.evaluation import evaluate
from agentproof.runner.fixtures import build_support_manifest
from agentproof.runner.supervisor import supervise


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # The default diagnostic includes the rejected argument value.
        self.print_usage(sys.stderr)
        self.exit(2, "Invalid arguments. Use --help for usage.\n")


def _parser() -> argparse.ArgumentParser:
    parser = _ArgumentParser(prog="agentproof", allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Evaluate a built-in fixture", allow_abbrev=False)
    run.add_argument("--fixture", choices=("reference", "faulty"), required=True)
    run.add_argument("--json", action="store_true", help="Write the canonical decision as JSON")
    return parser


def _write_decision(decision: Decision, *, as_json: bool) -> None:
    if as_json:
        sys.stdout.buffer.write(decision.canonical_bytes() + b"\n")
        return
    score = "" if decision.score_bps is None else f" ({decision.score_bps}/10000)"
    print(f"{decision.status}{score}")
    if decision.reasons:
        print(", ".join(decision.reasons))


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    profile = cast(Literal["reference", "faulty"], args.fixture)
    try:
        manifest = build_support_manifest(profile)
        result = supervise(manifest)
        trace = result.trace
        if trace is None or result.outcome in {"fixture_error", "invalid_stream"}:
            print(f"Fixture execution failed ({result.outcome}).", file=sys.stderr)
            return 2
        if result.outcome != "completed" and trace.seal is not None:
            raise InvalidInput("Interrupted fixture has a sealed trace")
        decision = evaluate(manifest, trace)
        _write_decision(decision, as_json=args.json)
    except InvalidInput:
        print("Run inputs or evidence failed validation.", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Fixture execution interrupted.", file=sys.stderr)
        return 2
    except Exception:
        # Keep diagnostics at this boundary free of exception values and trace contents.
        print("Fixture execution failed.", file=sys.stderr)
        return 2
    return 0 if decision.status == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
