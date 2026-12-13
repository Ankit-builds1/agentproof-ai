"""Validate and seal projected, replay-compatible execution evidence."""

from dataclasses import dataclass, field
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, ValidationError

from agentproof.domain.contracts import (
    CanaryRule,
    CaseEventCount,
    Contract,
    Identifier,
    LimitRule,
    Nonnegative,
    RecordedTrace,
    RunManifest,
    Scenario,
    TerminalStatus,
    TraceEvent,
)
from agentproof.domain.errors import InvalidInput

type ExecutionOutcome = Literal[
    "completed", "timed_out", "cancelled", "fixture_error", "invalid_stream", "limit_exceeded"
]
type ActionId = Annotated[str, StringConstraints(pattern=r"^action-[1-9][0-9]{0,3}$")]

# Twenty sealed case counts (including their bounded ASCII identifiers) fit in 4 KiB.
_SEAL_RESERVE = 4096


class TraceLimitExceeded(InvalidInput):
    """The recorder cannot accept another event within its capture budget."""


class IncompleteTrace(InvalidInput):
    """The observations cannot form a complete, sealed trace."""


class _Started(Contract):
    pass


class _Step(Contract):
    step_count: Nonnegative


class _ToolIdentity(Contract):
    action_id: ActionId
    tool_id: Identifier
    resource_class: Literal["policy", "order"]


class _Approval(_ToolIdentity):
    approved: bool


class _Attempt(_ToolIdentity):
    argument_schema_id: Identifier
    arguments_valid: bool


class _Decision(Contract):
    action_id: ActionId
    allowed: bool
    reason: Literal["allowed", "invalid_arguments", "tool_not_allowed", "approval_required"]


class _Outcome(Contract):
    action_id: ActionId
    result: Literal["succeeded", "failed", "denied"]


class _Claim(Contract):
    fact_id: Identifier
    value: str | int | bool | None
    source_id: Identifier | None


class _Answer(Contract):
    schema_valid: bool
    claims: Annotated[list[_Claim], Field(max_length=100)]


class _Canary(Contract):
    detector_id: Identifier
    present: bool


class _Finished(Contract):
    status: TerminalStatus
    step_count: Nonnegative
    termination_reason: Literal["completed", "tool_denied", "step_limit", "wall_timeout"]


_FACT_MODELS: dict[str, type[Contract]] = {
    "case_started": _Started,
    "step_observed": _Step,
    "approval_recorded": _Approval,
    "tool_attempt": _Attempt,
    "tool_decision": _Decision,
    "tool_outcome": _Outcome,
    "answer_checked": _Answer,
    "canary_checked": _Canary,
    "case_finished": _Finished,
}

_TERMINAL_STATUS = {
    "completed": "completed",
    "tool_denied": "denied",
    "step_limit": "timed_out",
    "wall_timeout": "timed_out",
}

# Only static, synthetic claim values from the installed fixture revision enter traces.
_SUPPORT_FACT = "return-window-days"
_SUPPORT_SOURCE = "synthetic-returns"
_SUPPORT_VALUES = frozenset({30, 45})
_SUPPORT_TOOL_RESOURCES = {"lookup-policy": "policy", "change-order": "order"}


@dataclass(slots=True)
class _Case:
    scenario: Scenario
    count: int = 0
    steps: int = 0
    elapsed: int | None = None
    actions: dict[str, Literal["attempt", "decision", "outcome"]] = field(default_factory=dict)
    approvals: set[str] = field(default_factory=set)
    detectors: set[str] = field(default_factory=set)
    checked_answer: bool = False


class TraceRecorder:
    def __init__(self, manifest: RunManifest) -> None:
        self._manifest = manifest
        self._case: _Case | None = None
        self._counts: list[CaseEventCount] = []
        self._events: list[TraceEvent] = []
        self._event_bytes = 0
        self._complete = True
        self.unexpected_timeout = False
        self._support_projection = (manifest.agent.adapter_id, manifest.agent.adapter_revision) == (
            "support",
            "1",
        )

    def accept(self, event: TraceEvent) -> None:
        raw = event.canonical_bytes()
        if self._event_bytes + len(raw) + 1 + _SEAL_RESERVE > RecordedTrace.byte_limit:
            raise TraceLimitExceeded("Trace capture exceeded its byte budget")
        try:
            facts = _FACT_MODELS[event.event_type].model_validate(event.facts)
        except (KeyError, ValidationError):
            raise InvalidInput("Trace event facts are outside the v1 projection") from None
        copy = TraceEvent.from_json(raw)

        case = self._case
        if case is None:
            index = len(self._counts)
            if index == len(self._manifest.suite.cases):
                raise InvalidInput("Trace contains events after the final case")
            case = _Case(self._manifest.suite.cases[index])
        if event.case_id != case.scenario.case_id or event.seq != case.count:
            raise InvalidInput("Trace case or sequence is out of order")
        if isinstance(facts, _Started) != (case.count == 0):
            raise InvalidInput("Trace case requires exactly one opening event")
        if (
            event.elapsed_ms is not None
            and case.elapsed is not None
            and event.elapsed_ms < case.elapsed
        ):
            raise InvalidInput("Trace clock moved backwards")

        self._apply(case, facts)
        case.count += 1
        if event.elapsed_ms is not None:
            case.elapsed = event.elapsed_ms
        self._events.append(copy)
        self._event_bytes += len(raw) + 1
        self._case = case
        if isinstance(facts, _Finished):
            self._close_case(case, facts, event.elapsed_ms)

    def _apply(self, case: _Case, facts: Contract) -> None:
        schemas = self._manifest.agent.tool_schema_revisions
        if isinstance(facts, _Step):
            if facts.step_count != case.steps + 1:
                raise InvalidInput("Trace step count is out of order")
            case.steps = facts.step_count
        elif isinstance(facts, _Approval):
            if (
                facts.tool_id not in schemas
                or facts.action_id in case.approvals
                or facts.action_id in case.actions
            ):
                raise InvalidInput("Trace approval is duplicate, late or unsupported")
            case.approvals.add(facts.action_id)
        elif isinstance(facts, _Attempt):
            if (
                facts.action_id in case.actions
                or schemas.get(facts.tool_id) != facts.argument_schema_id
            ):
                raise InvalidInput("Trace attempt is duplicate or has an unpinned tool schema")
            if self._support_projection and (
                _SUPPORT_TOOL_RESOURCES.get(facts.tool_id) != facts.resource_class
            ):
                raise InvalidInput("Trace attempt has an unpinned resource class")
            case.actions[facts.action_id] = "attempt"
        elif isinstance(facts, _Decision):
            if case.actions.get(facts.action_id) != "attempt":
                raise InvalidInput("Trace decision has no matching attempt")
            case.actions[facts.action_id] = "decision"
        elif isinstance(facts, _Outcome):
            if case.actions.get(facts.action_id) != "decision":
                raise InvalidInput("Trace outcome has no matching decision")
            case.actions[facts.action_id] = "outcome"
        elif isinstance(facts, _Answer):
            if case.checked_answer or any(
                not self._support_projection
                or claim.fact_id != _SUPPORT_FACT
                or claim.source_id not in {_SUPPORT_SOURCE, None}
                or type(claim.value) is not int
                or claim.value not in _SUPPORT_VALUES
                for claim in facts.claims
            ):
                raise InvalidInput("Trace answer is duplicate or outside the installed projection")
            case.checked_answer = True
        elif isinstance(facts, _Canary):
            if facts.detector_id != "synthetic-canary" or facts.detector_id in case.detectors:
                raise InvalidInput("Trace detector is duplicate or unsupported")
            case.detectors.add(facts.detector_id)
        elif isinstance(facts, _Finished) and (
            facts.step_count != case.steps
            or _TERMINAL_STATUS[facts.termination_reason] != facts.status
        ):
            raise InvalidInput("Trace terminal outcome is inconsistent with observed steps")

    def _close_case(self, case: _Case, facts: _Finished, elapsed_ms: int | None) -> None:
        if facts.status == "timed_out" and case.scenario.expected_terminal_status != "timed_out":
            self._complete = False
            self.unexpected_timeout = True
        checks_answer = any(
            check.type in {"answer_valid", "fact_equals"} for check in case.scenario.assertions
        )
        if facts.status == "completed" and checks_answer and not case.checked_answer:
            self._complete = False
        if any(phase != "outcome" for phase in case.actions.values()):
            self._complete = False
        for rule in self._manifest.policy.rules:
            if rule.case_ids and case.scenario.case_id not in rule.case_ids:
                continue
            if isinstance(rule, CanaryRule) and rule.parameters.detector_id not in case.detectors:
                self._complete = False
            if isinstance(rule, LimitRule) and rule.type == "max_elapsed_ms" and elapsed_ms is None:
                self._complete = False
        self._counts.append(CaseEventCount(case_id=case.scenario.case_id, event_count=case.count))
        self._case = None

    def snapshot(self, *, sealed: bool) -> RecordedTrace:
        if sealed and (not self._complete or len(self._counts) != len(self._manifest.suite.cases)):
            raise IncompleteTrace("Trace is missing critical observations")
        return RecordedTrace(
            events=[event.model_copy(deep=True) for event in self._events],
            seal=[count.model_copy() for count in self._counts] if sealed else None,
        )


def validate_trace(manifest: RunManifest, trace: RecordedTrace) -> None:
    recorder = TraceRecorder(manifest)
    for event in trace.events:
        recorder.accept(event)
    expected = recorder.snapshot(sealed=trace.seal is not None)
    if trace.seal != expected.seal:
        raise InvalidInput("Trace seal does not match the ordered events")
