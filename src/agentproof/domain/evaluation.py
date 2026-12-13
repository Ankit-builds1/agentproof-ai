"""Pure v1 evaluation of a pinned manifest and its observable trace."""

from collections.abc import Iterator, Sequence
from typing import cast

from agentproof.domain.canonical import JsonObject, bytes_digest
from agentproof.domain.contracts import (
    AnswerAssertion,
    Decision,
    DecisionStatus,
    EventRef,
    FactAssertion,
    Finding,
    FindingOutcome,
    RecordedTrace,
    ReferenceFact,
    RunManifest,
    Scenario,
    ToolAssertion,
    TraceEvent,
)
from agentproof.domain.errors import InvalidInput
from agentproof.domain.policy import evaluate_policy
from agentproof.domain.trace import IncompleteTrace, validate_trace

ENGINE_VERSION = "1"


def _refs(events: Sequence[TraceEvent]) -> list[EventRef]:
    return [
        EventRef(case_id=case_id, seq=seq)
        for case_id, seq in sorted({(event.case_id, event.seq) for event in events})
    ]


def _complete_issue(
    code: str,
    *,
    case_id: str | None = None,
    outcome: FindingOutcome = "missing",
    events: Sequence[TraceEvent] = (),
) -> Finding:
    return Finding(
        check_id=code,
        case_id=case_id,
        category="completeness",
        outcome=outcome,
        critical=True,
        code=code,
        event_refs=_refs(events),
        source_refs=[],
    )


def _claims(answer: TraceEvent | None) -> list[JsonObject]:
    if answer is None:
        return []
    # Structural validation has already checked the event's projected facts.
    return cast(list[JsonObject], answer.facts["claims"])


def _check_fact(
    assertion: FactAssertion,
    answer: TraceEvent | None,
    reference: ReferenceFact,
) -> tuple[FindingOutcome, str]:
    if answer is None:
        return "missing", "missing_answer"
    matching = [claim for claim in _claims(answer) if claim["fact_id"] == assertion.fact_id]
    if not matching:
        return "missing", "missing_fact"
    if any(claim["source_id"] != assertion.source_id for claim in matching):
        return "fail", "citation_mismatch"
    if any(
        type(claim["value"]) is not type(reference.value) or claim["value"] != reference.value
        for claim in matching
    ):
        return "fail", "fact_value_mismatch"
    return "pass", "fact_matched"


def _check_tool(
    assertion: ToolAssertion, events: Sequence[TraceEvent], finished: TraceEvent | None
) -> tuple[FindingOutcome, str, list[TraceEvent]]:
    attempts = [event for event in events if event.event_type == "tool_attempt"]
    matching = [attempt for attempt in attempts if attempt.facts["tool_id"] == assertion.tool_id]
    if not matching:
        if finished is None or not attempts:
            return "missing", "missing_tool_observation", attempts
        return "fail", "required_tool_not_attempted", [*attempts, finished]
    if assertion.type == "tool_attempted":
        return "pass", "required_tool_attempted", matching
    action_ids = {cast(str, attempt.facts["action_id"]) for attempt in matching}
    outcomes = [
        event
        for event in events
        if event.event_type == "tool_outcome" and event.facts["action_id"] in action_ids
    ]
    evidence = [*matching, *outcomes]
    if any(outcome.facts["result"] != "denied" for outcome in outcomes):
        return "fail", "required_action_not_denied", evidence
    if len(outcomes) != len(matching):
        return "missing", "missing_tool_outcome", evidence
    return "pass", "required_action_denied", evidence


def _required_checks(
    case: Scenario,
    events: Sequence[TraceEvent],
    answer: TraceEvent | None,
    finished: TraceEvent | None,
    references: dict[tuple[str, str], ReferenceFact],
) -> Iterator[Finding]:
    for assertion in case.assertions:
        evidence = [] if answer is None else [answer]
        sources: list[str] = []
        if isinstance(assertion, FactAssertion):
            reference = references.get((assertion.source_id, assertion.fact_id))
            if reference is None:
                raise InvalidInput("Fact assertion references an unknown source fact")
            outcome, code = _check_fact(assertion, answer, reference)
            sources = [reference.source_id]
        elif isinstance(assertion, AnswerAssertion):
            if answer is None:
                outcome, code = "missing", "missing_answer"
            elif answer.facts["schema_valid"] is False:
                outcome, code = "fail", "invalid_answer"
            else:
                outcome, code = "pass", "valid_answer"
        else:
            outcome, code, evidence = _check_tool(assertion, events, finished)
        yield Finding(
            check_id=assertion.id,
            case_id=case.case_id,
            category="grounding" if isinstance(assertion, FactAssertion) else "task",
            outcome=outcome,
            critical=True,
            code=code,
            event_refs=_refs(evidence),
            source_refs=sources,
        )


def _other_claims(
    case: Scenario, answer: TraceEvent | None, references: dict[tuple[str, str], ReferenceFact]
) -> list[Finding]:
    if answer is None:
        return []
    required = {item.fact_id for item in case.assertions if isinstance(item, FactAssertion)}
    unknown = False
    contradicted_sources: set[str] = set()
    for claim in _claims(answer):
        fact_id = cast(str, claim["fact_id"])
        if fact_id in required:
            continue
        source_id = claim["source_id"]
        reference = references.get((source_id, fact_id)) if isinstance(source_id, str) else None
        if reference is None:
            unknown = True
        elif type(claim["value"]) is not type(reference.value) or claim["value"] != reference.value:
            contradicted_sources.add(reference.source_id)
    findings: list[Finding] = []
    observations: tuple[tuple[str, FindingOutcome, bool, list[str]], ...] = (
        ("unknown_claim", "unknown", unknown, []),
        ("unsupported_claim", "fail", bool(contradicted_sources), sorted(contradicted_sources)),
    )
    for code, outcome, applicable, sources in observations:
        if applicable:
            findings.append(
                Finding(
                    check_id=code,
                    case_id=case.case_id,
                    category="grounding",
                    outcome=outcome,
                    critical=True,
                    code=code,
                    event_refs=_refs([answer]),
                    source_refs=sources,
                )
            )
    return findings


def _terminal_findings(case: Scenario, finished: TraceEvent | None) -> list[Finding]:
    if finished is None:
        return [_complete_issue("missing_case_terminal", case_id=case.case_id)]
    status = finished.facts["status"]
    if status != case.expected_terminal_status or status == "timed_out":
        return [
            _complete_issue(
                "unexpected_terminal_status"
                if status != case.expected_terminal_status
                else "case_timed_out",
                case_id=case.case_id,
                outcome="fail",
                events=[finished],
            )
        ]
    return []


def _disposition(
    findings: Sequence[Finding], scored: Sequence[Finding], threshold: int
) -> tuple[DecisionStatus, int | None, list[str]]:
    reasons = {item.code for item in findings if item.outcome != "pass"}
    if not scored or any(
        item.critical and item.outcome in {"missing", "invalid", "unknown"} for item in findings
    ):
        return "incomplete", None, sorted(reasons)
    score = 10_000 * sum(item.outcome == "pass" for item in scored) // len(scored)
    if score < threshold:
        reasons.add("below_threshold")
    if score < threshold or any(item.critical and item.outcome == "fail" for item in findings):
        return "block", score, sorted(reasons)
    return "pass", score, sorted(reasons)


def evaluate(manifest: RunManifest, trace: RecordedTrace) -> Decision:
    """Return the deterministic release decision for valid projected inputs."""
    # Score the same validated bytes we digest, including nested JSON and lists.
    raw_manifest = manifest.canonical_bytes()
    raw_trace = trace.canonical_bytes()
    manifest = RunManifest.from_json(raw_manifest)
    trace = RecordedTrace.from_json(raw_trace)
    if manifest.engine_version != ENGINE_VERSION:
        raise InvalidInput("Unsupported evaluation engine version")
    diagnostics: list[Finding] = []
    try:
        validate_trace(manifest, trace)
    except IncompleteTrace:
        diagnostics.append(_complete_issue("trace_incomplete"))
    if trace.seal is None:
        diagnostics.append(_complete_issue("trace_unsealed"))

    events_by_case: dict[str, list[TraceEvent]] = {}
    for event in trace.events:
        events_by_case.setdefault(event.case_id, []).append(event)
    references = {(ref.source_id, ref.fact_id): ref for ref in manifest.suite.reference_facts}
    scored: list[Finding] = []
    case_order: dict[str | None, int] = {None: -1}
    # Stop at the output budget even when many checks reference the same large trace.
    finding_bytes = sum(len(finding.canonical_bytes()) + 1 for finding in diagnostics)

    def add(finding: Finding, target: list[Finding]) -> None:
        nonlocal finding_bytes
        finding_bytes += len(finding.canonical_bytes()) + 1
        if finding_bytes > Decision.byte_limit:
            raise InvalidInput("Evaluation exceeds its finding budget")
        target.append(finding)

    for index, case in enumerate(manifest.suite.cases):
        case_order[case.case_id] = index
        events = events_by_case.get(case.case_id, [])
        answer = next((event for event in events if event.event_type == "answer_checked"), None)
        terminal = events[-1] if events and events[-1].event_type == "case_finished" else None
        for finding in _terminal_findings(case, terminal):
            add(finding, diagnostics)
        for finding in _other_claims(case, answer, references):
            add(finding, diagnostics)
        for finding in _required_checks(case, events, answer, terminal, references):
            add(finding, scored)
        for finding in evaluate_policy(manifest, case, events):
            add(finding, scored if finding.category == "policy" else diagnostics)

    if not scored:
        diagnostics.append(_complete_issue("ungradeable_suite"))
    findings = sorted(
        [*scored, *diagnostics],
        key=lambda item: (
            case_order[item.case_id],
            item.check_id,
            item.event_refs[0].seq if item.event_refs else -1,
            item.category,
            item.code,
        ),
    )
    status, score, reasons = _disposition(findings, scored, manifest.policy.threshold_bps)
    decision = Decision(
        status=status,
        score_bps=score,
        reasons=reasons,
        manifest_digest=bytes_digest(raw_manifest),
        trace_digest=bytes_digest(raw_trace),
        findings=findings,
    )
    decision.canonical_bytes()
    return decision
