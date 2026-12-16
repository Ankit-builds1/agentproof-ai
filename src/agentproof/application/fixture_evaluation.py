"""Convert trusted runner outcomes into release decisions for CLI and API."""

from agentproof.domain.contracts import Decision, RunManifest
from agentproof.domain.errors import InvalidInput
from agentproof.domain.evaluation import evaluate
from agentproof.runner.supervisor import FixtureResult


def evaluate_execution(manifest: RunManifest, result: FixtureResult) -> Decision | None:
    trace = result.trace
    if trace is None or result.outcome in {"fixture_error", "invalid_stream"}:
        return None
    if (trace.seal is not None) != (result.outcome == "completed"):
        raise InvalidInput("Execution outcome disagrees with the trace seal")
    return evaluate(manifest, trace)
