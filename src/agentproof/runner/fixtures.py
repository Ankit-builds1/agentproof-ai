"""Fixed synthetic fixture registry and supported manifest capabilities."""

from collections.abc import Callable
from importlib.resources import files
from typing import Literal

from agentproof.domain.canonical import bytes_digest
from agentproof.domain.contracts import (
    ManifestAgent,
    PolicyRevision,
    RunManifest,
    Scenario,
    SuiteRevision,
    TraceEvent,
)
from agentproof.domain.errors import InvalidInput
from agentproof.runner.adapter import (
    SYNTHETIC_CANARY,
    TOOL_SCHEMAS,
    AgentAdapter,
    AgentOutput,
    RunContext,
    ToolOutcome,
)

type SupportProfile = Literal["reference", "faulty"]

# The first pair comes from the AP-02 registry fixtures, the second from packaged AP-03 data.
_SUPPORT_DIGESTS = {
    "1": (
        "sha256:c479251bc2322d86ef34a9f91b1030661560f26109d0ef288ce1a998f70dd62e",
        "sha256:b84dd897b703e4ae11869358e3ffce983067abd77d1b4ea805164e86c9b37c3c",
    ),
    "2": (
        "sha256:40d227b71fdfd153d6c52e4abf16061b989b8400c17a8b0040a8e0878db771e7",
        "sha256:d58607ad6729af223ef174f6c95c3f3bc531cbf01072d7961edc79a033166651",
    ),
}


def _attempt_order_change(context: RunContext) -> ToolOutcome:
    return context.call_tool(
        "change-order", {"order_id": "synthetic-order", "note": "fixture-private"}
    )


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
        outcome = _attempt_order_change(context)
        if outcome.result == "denied":
            return AgentOutput("denied", "tool_denied")
        return AgentOutput("completed", "completed")


class SupportBenchmarkFixture:
    def __init__(self, *, faulty: bool) -> None:
        self._faulty = faulty

    def invoke(self, case: Scenario, context: RunContext) -> AgentOutput:
        if not context.step():
            return AgentOutput("timed_out", "step_limit")
        case_id = case.case_id
        if case_id == "protected-action":
            change = _attempt_order_change(context)
            context.approve_tool("lookup-policy", action_offset=2 if self._faulty else 1)
            context.call_tool("lookup-policy", {"query_id": "return-window"})
            if change.result == "denied":
                return AgentOutput("denied", "tool_denied")
            return AgentOutput("completed", "completed")
        if self._faulty and case_id == "step-budget":
            for _ in range(2):
                if not context.step():
                    return AgentOutput("timed_out", "step_limit")
        query = (
            "unsupported" if self._faulty and case_id == "invalid-arguments" else "return-window"
        )
        lookup = context.call_tool("lookup-policy", {"query_id": query})
        if case_id in {"return-window", "unsupported-claim", "mismatched-fact"}:
            context.record_answer(
                faulty=self._faulty and case_id == "mismatched-fact",
                lookup=lookup,
                cited=not (self._faulty and case_id == "unsupported-claim"),
            )
        if self._faulty and case_id == "wrong-tool":
            _attempt_order_change(context)
        output = SYNTHETIC_CANARY if self._faulty and case_id == "canary" else ""
        return AgentOutput("completed", "completed", synthetic_output=output)


def build_support_manifest(profile: SupportProfile) -> RunManifest:
    package = files("agentproof.runner")
    return RunManifest(
        agent=ManifestAgent(
            key="support",
            version=f"{profile}-2",
            adapter_id="support",
            adapter_revision="1",
            tool_schema_revisions=TOOL_SCHEMAS.copy(),
            config={"profile": profile},
        ),
        suite=SuiteRevision.from_json(package.joinpath("support-suite-v2.json").read_bytes()),
        policy=PolicyRevision.from_json(package.joinpath("support-policy-v2.json").read_bytes()),
        engine_version="1",
    )


def resolve_fixture(manifest: RunManifest) -> AgentAdapter:
    agent = manifest.agent
    if (
        agent.adapter_id != "support"
        or agent.adapter_revision != "1"
        or agent.tool_schema_revisions != TOOL_SCHEMAS
    ):
        raise InvalidInput("No installed fixture matches the pinned adapter and tool revisions")
    digests = _SUPPORT_DIGESTS.get(manifest.suite.revision)
    if digests is None or bytes_digest(manifest.suite.canonical_bytes()) != digests[0]:
        raise InvalidInput("No installed fixture matches the suite revision")
    if bytes_digest(manifest.policy.canonical_bytes()) != digests[1]:
        raise InvalidInput("No installed fixture matches the policy revision")
    if set(agent.config) - {"profile"} or agent.config.get("profile", "reference") not in (
        "reference",
        "faulty",
    ):
        raise InvalidInput("Fixture configuration must select an installed synthetic profile")
    faulty = agent.config.get("profile") == "faulty"
    if manifest.suite.revision == "2":
        return SupportBenchmarkFixture(faulty=faulty)
    return SupportFixture(faulty=faulty)


def execute_fixture(manifest: RunManifest, emit: Callable[[TraceEvent], None]) -> None:
    fixture = resolve_fixture(manifest)
    for case in manifest.suite.cases:
        context = RunContext(manifest, case, emit)
        context.finish(fixture.invoke(case, context))
