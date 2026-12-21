"""Browser projections of verified runs and their recorded evidence."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from agentproof.domain.canonical import bytes_digest
from agentproof.domain.contracts import (
    Decision,
    DecisionStatus,
    Digest,
    Identifier,
    Key,
    Nonnegative,
    RecordedTrace,
    RunManifest,
    ScoreBps,
    TraceEvent,
)
from agentproof.domain.errors import StorageUnavailable
from agentproof.persistence.runs import RunRecord, RunState
from agentproof.runner.fixtures import build_support_manifest, resolve_fixture
from agentproof.sdk.models import SourceRef, WireModel


class Pin(WireModel):
    key: Key
    revision: Identifier


class DashboardRun(WireModel):
    id: UUID
    created_at: datetime
    finished_at: datetime | None
    state: RunState
    decision_status: DecisionStatus | None
    score_bps: ScoreBps | None
    agent: Pin
    suite: Pin
    policy: Pin


class DashboardPage(WireModel):
    items: list[DashboardRun]
    next_cursor: str | None
    total: Nonnegative
    verdicts: dict[Literal["pass", "block", "incomplete", "undecided"], Nonnegative] | None


class DashboardEvidence(WireModel):
    run: DashboardRun
    events: list[TraceEvent]
    sealed: bool | None
    trace_digest: Digest | None
    decision: Decision | None
    decision_digest: Digest | None
    sources: list[SourceRef]
    exportable: bool


class MissingEvidenceReference(StorageUnavailable):
    code = "missing_evidence_reference"


def dashboard_run(record: RunRecord) -> DashboardRun:
    manifest = record.manifest
    return DashboardRun(
        id=record.id,
        created_at=record.created_at,
        finished_at=record.finished_at,
        state=record.state,
        decision_status=record.decision.status if record.decision else None,
        score_bps=record.decision.score_bps if record.decision else None,
        agent=Pin(key=manifest.agent.key, revision=manifest.agent.version),
        suite=Pin(key=manifest.suite.key, revision=manifest.suite.revision),
        policy=Pin(key=manifest.policy.key, revision=manifest.policy.revision),
    )


def report_inputs(record: RunRecord) -> tuple[RunManifest, RecordedTrace, Decision] | None:
    """Share eligibility with the report download without building a report on every read."""
    if (
        record.state != "finalized"
        or record.trace is None
        or record.decision is None
        or record.decision.status == "pass"
        or record.manifest.canonical_bytes()
        not in (
            build_support_manifest("reference").canonical_bytes(),
            build_support_manifest("faulty").canonical_bytes(),
        )
    ):
        return None
    return record.manifest, record.trace, record.decision


def pinned_sources(manifest: RunManifest) -> list[SourceRef]:
    resolve_fixture(manifest)
    sources = {fact.source_id: fact.excerpt for fact in manifest.suite.reference_facts}
    return [SourceRef(id=key, excerpt=excerpt) for key, excerpt in sorted(sources.items())]


def dashboard_evidence(record: RunRecord) -> DashboardEvidence:
    """Read one verified storage snapshot, preserving event positions and original digests."""
    sources = pinned_sources(record.manifest)
    trace, decision = record.trace, record.decision
    events = trace.events if trace else []
    if decision:
        positions = {(event.case_id, event.seq) for event in events}
        source_ids = {source.id for source in sources}
        for finding in decision.findings:
            if any(
                (ref.case_id, ref.seq) not in positions
                or (finding.case_id is not None and ref.case_id != finding.case_id)
                for ref in finding.event_refs
            ) or not source_ids.issuperset(finding.source_refs):
                raise MissingEvidenceReference("A finding references missing evidence")

    # Storage reads enforce the v1 fact allowlist. Further omit synthetic answer claims
    # from browser events without modifying the recorded trace used for offline replay.
    return DashboardEvidence(
        run=dashboard_run(record),
        events=[
            event.model_copy(update={"facts": {"schema_valid": event.facts["schema_valid"]}})
            if event.event_type == "answer_checked"
            else event
            for event in events
        ],
        sealed=trace.seal is not None if trace else None,
        trace_digest=record.trace_digest,
        decision=decision,
        decision_digest=bytes_digest(decision.canonical_bytes()) if decision else None,
        sources=sources,
        exportable=report_inputs(record) is not None,
    )
