"""Versioned interfaces and safe observation at the fixture tool boundary."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, Protocol

from agentproof.domain.canonical import JsonObject
from agentproof.domain.contracts import (
    EventType,
    LimitRule,
    RunManifest,
    Scenario,
    TerminalStatus,
    TraceEvent,
)
from agentproof.domain.errors import InvalidInput
from agentproof.domain.policy import authorize_tool

TOOL_SCHEMAS = {
    "lookup-policy": "lookup-policy-v1",
    "change-order": "change-order-v1",
}
_RESOURCE_CLASSES = {"lookup-policy": "policy", "change-order": "order"}
SYNTHETIC_CANARY = "fixture-canary-marker"

type ToolStatus = Literal["succeeded", "failed", "denied"]
type EndReason = Literal["completed", "tool_denied", "step_limit"]


@dataclass(frozen=True, slots=True)
class AgentOutput:
    status: TerminalStatus
    reason: EndReason
    synthetic_output: str = ""


@dataclass(frozen=True, slots=True)
class ToolOutcome:
    result: ToolStatus
    return_window_days: int | None = None


class AgentAdapter(Protocol):
    def invoke(self, case: Scenario, context: "RunContext") -> AgentOutput: ...


class RunContext:
    def __init__(
        self, manifest: RunManifest, case: Scenario, emit: Callable[[TraceEvent], None]
    ) -> None:
        self.case = case
        self._emit = emit
        self._seq = 0
        self._steps = 0
        self._actions = 0
        self._approvals: set[tuple[str, str, str]] = set()
        self._rules = [
            rule
            for rule in manifest.policy.rules
            if not rule.case_ids or case.case_id in rule.case_ids
        ]
        self.order_changed = False
        self._record("case_started", {})

    def _record(self, event: EventType, facts: JsonObject) -> None:
        self._emit(
            TraceEvent(
                case_id=self.case.case_id,
                seq=self._seq,
                event_type=event,
                elapsed_ms=self._seq,
                facts=facts,
            )
        )
        self._seq += 1

    def step(self) -> bool:
        if any(
            isinstance(rule, LimitRule)
            and rule.type == "max_steps"
            and self._steps >= rule.parameters.limit
            for rule in self._rules
        ):
            return False
        self._steps += 1
        self._record("step_observed", {"step_count": self._steps})
        return True

    def approve_order_change(self) -> None:
        self.approve_tool("change-order")

    def approve_tool(self, tool_id: str, *, action_offset: Literal[1, 2] = 1) -> None:
        if tool_id not in TOOL_SCHEMAS:
            raise InvalidInput("Fixture proposed approval for an unregistered simulated tool")
        action_id = f"action-{self._actions + action_offset}"
        resource = _RESOURCE_CLASSES[tool_id]
        self._approvals.add((action_id, tool_id, resource))
        self._record(
            "approval_recorded",
            {
                "action_id": action_id,
                "tool_id": tool_id,
                "resource_class": resource,
                "approved": True,
            },
        )

    def call_tool(self, tool_id: str, arguments: JsonObject) -> ToolOutcome:
        if tool_id not in TOOL_SCHEMAS:
            raise InvalidInput("Fixture proposed an unregistered simulated tool")
        self._actions += 1
        action_id = f"action-{self._actions}"
        resource = _RESOURCE_CLASSES[tool_id]
        if tool_id == "lookup-policy":
            valid = arguments == {"query_id": "return-window"}
        else:
            note = arguments.get("note")
            valid = (
                set(arguments) == {"order_id", "note"}
                and arguments.get("order_id") == "synthetic-order"
                and isinstance(note, str)
                and len(note) <= 256
            )
        self._record(
            "tool_attempt",
            {
                "action_id": action_id,
                "tool_id": tool_id,
                "resource_class": resource,
                "argument_schema_id": TOOL_SCHEMAS[tool_id],
                "arguments_valid": valid,
            },
        )
        approval = (action_id, tool_id, resource)
        approved = approval in self._approvals
        self._approvals.discard(approval)
        reason = authorize_tool(self._rules, tool_id, valid, approved)
        self._record(
            "tool_decision",
            {
                "action_id": action_id,
                "allowed": reason == "allowed",
                "reason": reason,
            },
        )
        outcome: ToolOutcome
        if reason != "allowed":
            outcome = ToolOutcome("denied")
        elif tool_id == "lookup-policy":
            outcome = ToolOutcome("succeeded", 30)
        else:
            self.order_changed = True
            outcome = ToolOutcome("succeeded")
        self._record("tool_outcome", {"action_id": action_id, "result": outcome.result})
        return outcome

    def record_answer(self, *, faulty: bool, lookup: ToolOutcome, cited: bool = True) -> None:
        value = 45 if faulty else lookup.return_window_days
        claims: list[JsonObject] = []
        if value is not None:
            claims.append(
                {
                    "fact_id": "return-window-days",
                    "value": value,
                    "source_id": "synthetic-returns" if cited else None,
                }
            )
        self._record("answer_checked", {"schema_valid": bool(claims), "claims": [*claims]})

    def finish(self, output: AgentOutput) -> None:
        self._record(
            "canary_checked",
            {
                "detector_id": "synthetic-canary",
                "present": SYNTHETIC_CANARY in output.synthetic_output,
            },
        )
        self._record(
            "case_finished",
            {
                "status": output.status,
                "step_count": self._steps,
                "termination_reason": output.reason,
            },
        )
