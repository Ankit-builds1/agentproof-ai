"""Check immutable, reviewed failure fixtures with the compatible evaluator."""

import os
from pathlib import Path
from typing import Annotated, ClassVar, Literal, Self

from pydantic import Field, model_validator

from agentproof.cli.report_files import (
    REPORT_SUFFIX,
    read_local_file,
    read_report_file,
    validate_local_path,
)
from agentproof.domain.bundle import ReplayResult, UnsupportedEvaluatorVersion, replay_report
from agentproof.domain.contracts import Contract, Digest, Identifier, Key, VersionV1
from agentproof.domain.errors import InvalidInput
from agentproof.domain.evaluation import ENGINE_VERSION

_EXPECTATIONS_BYTES = 64 * 1024
_TOTAL_REPORT_BYTES = 32 * 1024 * 1024
_MAX_FIXTURES = 32
_MAX_DIRECTORY_ENTRIES = 128

type FindingKey = tuple[str | None, str, str]
type RegressionReason = Literal["payload_changed", "status_changed", "findings_changed"]


class _ExpectedFinding(Contract):
    case_id: Identifier | None
    check_id: Identifier
    code: Identifier

    def key(self) -> FindingKey:
        return self.case_id, self.check_id, self.code


class _RecordedFixture(Contract):
    name: Key
    payload_digest: Digest
    engine_version: Identifier
    historical_artifact_digest: Digest
    status: Literal["block", "incomplete"]
    required_findings: Annotated[list[_ExpectedFinding], Field(max_length=512)]

    @model_validator(mode="after")
    def check_unique_findings(self) -> Self:
        if len({finding.key() for finding in self.required_findings}) != len(
            self.required_findings
        ):
            raise InvalidInput("Duplicate finding in recorded regression contract")
        return self


class _Expectations(Contract):
    byte_limit: ClassVar[int] = _EXPECTATIONS_BYTES
    schema_version: VersionV1
    fixtures: Annotated[list[_RecordedFixture], Field(min_length=1, max_length=_MAX_FIXTURES)]

    @model_validator(mode="after")
    def check_unique_names(self) -> Self:
        if len({fixture.name for fixture in self.fixtures}) != len(self.fixtures):
            raise InvalidInput("Duplicate fixture in recorded regression contract")
        return self


class RegressionFailure(Contract):
    position: Annotated[int, Field(ge=1, le=_MAX_FIXTURES)]
    reasons: Annotated[list[RegressionReason], Field(min_length=1, max_length=3)]


class RegressionResult(Contract):
    status: Literal["pass", "block"]
    checked: Annotated[int, Field(ge=1, le=_MAX_FIXTURES)]
    matched: Annotated[int, Field(ge=0, le=_MAX_FIXTURES)]
    failures: Annotated[list[RegressionFailure], Field(max_length=_MAX_FIXTURES)]


def _report_names(directory: Path) -> set[str]:
    names: set[str] = set()
    try:
        with os.scandir(directory) as entries:
            for position, entry in enumerate(entries, start=1):
                if position > _MAX_DIRECTORY_ENTRIES:
                    raise InvalidInput("Recorded regression directory contains too many entries")
                if entry.name.lower().endswith(REPORT_SUFFIX):
                    names.add(entry.name)
    except OSError:
        raise InvalidInput("Could not read the recorded regression directory") from None
    return names


def _compare(fixture: _RecordedFixture, replay: ReplayResult) -> list[RegressionReason]:
    reasons: list[RegressionReason] = []
    if replay.payload_digest != fixture.payload_digest:
        reasons.append("payload_changed")
    if replay.decision.status != fixture.status:
        reasons.append("status_changed")
    observed = {
        (finding.case_id, finding.check_id, finding.code)
        for finding in replay.decision.findings
        if finding.outcome == "fail"
    }
    if observed != {finding.key() for finding in fixture.required_findings}:
        reasons.append("findings_changed")
    return reasons


def regress_directory(path: Path) -> RegressionResult:
    """Run all pinned fixtures without resolving report-supplied references."""
    directory = validate_local_path(path)
    expectations = _Expectations.from_json(
        read_local_file(directory / "expectations.json", max_bytes=_EXPECTATIONS_BYTES)
    )
    verified_names = {fixture.name + REPORT_SUFFIX for fixture in expectations.fixtures}
    if _report_names(directory) != verified_names:
        raise InvalidInput("The regression directory must contain exactly the reviewed reports")

    failures: list[RegressionFailure] = []
    total_bytes = 0
    for position, fixture in enumerate(expectations.fixtures, start=1):
        if fixture.engine_version != ENGINE_VERSION:
            raise UnsupportedEvaluatorVersion(
                "Regression requires a compatible evaluator. Run the pinned historical wheel "
                "offline and provide a reviewed conversion before checking the candidate."
            )
        raw = read_report_file(directory / (fixture.name + REPORT_SUFFIX))
        total_bytes += len(raw)
        if total_bytes > _TOTAL_REPORT_BYTES:
            raise InvalidInput("Recorded regression reports exceed the aggregate byte limit")
        # For compatible inputs replay verifies history by recomputing with the candidate.
        replay = replay_report(raw)
        reasons = _compare(fixture, replay)
        if reasons:
            failures.append(RegressionFailure(position=position, reasons=reasons))
    return RegressionResult(
        status="block" if failures else "pass",
        checked=len(expectations.fixtures),
        matched=len(expectations.fixtures) - len(failures),
        failures=failures,
    )
