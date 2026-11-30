"""Fixed synthetic fixture registry and supported manifest capabilities."""

from collections.abc import Callable

from agentproof.domain.canonical import bytes_digest
from agentproof.domain.contracts import RunManifest, Scenario, TraceEvent
from agentproof.domain.errors import InvalidInput
from agentproof.runner.adapter import TOOL_SCHEMAS, AgentAdapter, AgentOutput, RunContext

# Canonical digests of the reviewed support-suite and support-policy registry fixtures.
_SUPPORT_SUITE_DIGEST = "sha256:c479251bc2322d86ef34a9f91b1030661560f26109d0ef288ce1a998f70dd62e"
_SUPPORT_POLICY_DIGEST = "sha256:b84dd897b703e4ae11869358e3ffce983067abd77d1b4ea805164e86c9b37c3c"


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
    if bytes_digest(manifest.suite.canonical_bytes()) != _SUPPORT_SUITE_DIGEST:
        raise InvalidInput("No installed fixture matches the suite revision")
    if bytes_digest(manifest.policy.canonical_bytes()) != _SUPPORT_POLICY_DIGEST:
        raise InvalidInput("No installed fixture matches the policy revision")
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
