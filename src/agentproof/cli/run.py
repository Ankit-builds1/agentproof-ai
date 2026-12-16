"""Installed commands for the deterministic release gate and portable reports."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Literal, NoReturn, cast
from uuid import UUID

from agentproof.cli.report_files import LocalFileError
from agentproof.domain.bundle import UnsupportedEvaluatorVersion
from agentproof.domain.contracts import Decision
from agentproof.domain.errors import InvalidInput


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
    run.add_argument("--report-out", type=Path, help="Save a portable failure report")
    for name, help_text in (
        ("inspect", "Verify and show portable report metadata"),
        ("replay", "Recompute a portable report's decision offline"),
    ):
        command = commands.add_parser(name, help=help_text, allow_abbrev=False)
        command.add_argument("report", type=Path)
        command.add_argument("--json", action="store_true", help="Write canonical JSON")
    regress = commands.add_parser(
        "regress", help="Check reviewed recorded failures", allow_abbrev=False
    )
    regress.add_argument("directory", type=Path)
    regress.add_argument("--json", action="store_true", help="Write canonical JSON")
    export = commands.add_parser(
        "export", help="Download a portable report from the local API", allow_abbrev=False
    )
    export.add_argument("--run", required=True, type=UUID)
    export.add_argument("--out", required=True, type=Path)
    export.add_argument("--base-url", help="Local API origin")
    return parser


def _write_decision(decision: Decision, *, as_json: bool) -> None:
    if as_json:
        sys.stdout.buffer.write(decision.canonical_bytes() + b"\n")
        return
    score = "" if decision.score_bps is None else f" ({decision.score_bps}/10000)"
    print(f"{decision.status}{score}")
    if decision.reasons:
        print(", ".join(decision.reasons))


def _run_fixture(
    profile: Literal["reference", "faulty"], *, as_json: bool, report_out: Path | None
) -> int:
    from agentproof.application.fixture_evaluation import evaluate_execution
    from agentproof.runner.fixtures import build_support_manifest
    from agentproof.runner.supervisor import supervise

    try:
        manifest = build_support_manifest(profile)
        result = supervise(manifest)
        trace = result.trace
        decision = evaluate_execution(manifest, result)
        if trace is None or decision is None:
            print(f"Fixture execution failed ({result.outcome}).", file=sys.stderr)
            return 2
        if report_out is not None:
            if decision.status == "pass":
                print("Passing fixture. No failure report was written.", file=sys.stderr)
            else:
                from agentproof.cli.report_files import write_report_file
                from agentproof.domain.bundle import build_report

                write_report_file(report_out, build_report(manifest, trace, decision))
        _write_decision(decision, as_json=as_json)
    except LocalFileError as error:
        print(str(error), file=sys.stderr)
        return 2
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


def _regress(directory: Path, *, as_json: bool) -> int:
    from agentproof.cli.regress import regress_directory

    try:
        result = regress_directory(directory)
        if as_json:
            sys.stdout.buffer.write(result.canonical_bytes() + b"\n")
        else:
            print(
                "Regression expectations matched."
                if result.status == "pass"
                else "Regression expectations changed."
            )
    except UnsupportedEvaluatorVersion:
        print(
            "Regression requires a compatible evaluator. Run the pinned historical wheel offline "
            "and provide a reviewed conversion before checking the candidate.",
            file=sys.stderr,
        )
        return 2
    except (InvalidInput, OSError):
        print("Regression inputs failed validation.", file=sys.stderr)
        return 2
    return 0 if result.status == "pass" else 1


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "run":
        profile = cast(Literal["reference", "faulty"], args.fixture)
        return _run_fixture(profile, as_json=args.json, report_out=args.report_out)
    if args.command == "regress":
        return _regress(args.directory, as_json=args.json)
    if args.command == "export":
        from agentproof.cli.export import export_report

        return export_report(args.run, args.out, args.base_url)

    from agentproof.cli.replay import run_report_command

    return run_report_command(
        args.report, inspect_only=args.command == "inspect", as_json=args.json
    )


if __name__ == "__main__":
    raise SystemExit(main())
