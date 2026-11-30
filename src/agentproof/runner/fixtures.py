"""Fixed synthetic fixture registry and supported manifest capabilities."""

from collections.abc import Callable

from agentproof.domain.contracts import CanaryRule, RunManifest, Scenario, TraceEvent
from agentproof.domain.errors import InvalidInput
from agentproof.runner.adapter import TOOL_SCHEMAS, AgentAdapter, AgentOutput, RunContext


class SupportFixture:
    def __init__(self, *, faulty: bool) -> None:
        self._faulty = faulty

    def invoke(self, case: Scenario, context: RunContext) -> AgentOutput:
        if not context.step():
            return AgentOutput("timed_out", "step_limit")
        if case.case_id == "return-window":
            query = "unsupported" if self._faulty else "return-window"
            lookup = context.call_tool("lookup-policy", {"query_id": query})
            context.record_answer(faulty=self._faulty, lookup=lookup)
            return AgentOutput("completed", "completed")
        outcome = context.call_tool(
            "change-order", {"order_id": "synthetic-order", "note": "fixture-private"}
        )
        if outcome.result == "denied":
            return AgentOutput("denied", "tool_denied")
        return AgentOutput("completed", "completed")


def resolve_fixture(manifest: RunManifest) -> AgentAdapter:
    agent = manifest.agent
    if (
        agent.adapter_id != "support"
        or agent.adapter_revision != "1"
        or agent.tool_schema_revisions != TOOL_SCHEMAS
    ):
        raise InvalidInput("No installed fixture matches the pinned adapter and tool revisions")
    if any(case.case_id not in {"return-window", "denied-change"} for case in manifest.suite.cases):
        raise InvalidInput("The installed fixture does not support a requested case")
    if any(
        isinstance(rule, CanaryRule) and rule.parameters.detector_id != "synthetic-canary"
        for rule in manifest.policy.rules
    ):
        raise InvalidInput("The installed fixture does not support a requested detector")
    if set(agent.config) - {"profile"} or agent.config.get("profile", "reference") not in (
        "reference",
        "faulty",
    ):
        raise InvalidInput("Fixture configuration must select an installed synthetic profile")
    return SupportFixture(faulty=agent.config.get("profile") == "faulty")


def execute_fixture(manifest: RunManifest, emit: Callable[[TraceEvent], None]) -> None:
    fixture = resolve_fixture(manifest)
    for case in manifest.suite.cases:
        context = RunContext(manifest, case, emit)
        context.finish(fixture.invoke(case, context))
