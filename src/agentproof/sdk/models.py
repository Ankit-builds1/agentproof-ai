"""Versioned API response models shared by the local server and SDK."""

from datetime import datetime
from typing import ClassVar, Literal
from uuid import UUID

from agentproof.domain.canonical import MAX_REPORT_BYTES, JsonObject
from agentproof.domain.contracts import (
    Contract,
    Decision,
    DecisionStatus,
    Digest,
    Identifier,
    TraceEvent,
    VersionV1,
)


class WireModel(Contract):
    byte_limit: ClassVar[int] = MAX_REPORT_BYTES
    dump_mode: ClassVar[Literal["json"]] = "json"


class RevisionRef(WireModel):
    id: UUID
    key: str
    revision: str | None = None
    digest: Digest | None = None


class Catalog(WireModel):
    agent_versions: list[RevisionRef]
    suite_revisions: list[RevisionRef]
    policy_revisions: list[RevisionRef]


class RunSummary(WireModel):
    id: UUID
    state: Literal["running", "finalized", "execution_error", "abandoned"]
    agent_version_id: UUID
    suite_revision_id: UUID
    policy_revision_id: UUID
    created_at: datetime
    decision_status: DecisionStatus | None


class RunRecord(RunSummary):
    decision: Decision | None


class RunPage(WireModel):
    items: list[RunSummary]
    next_cursor: str | None


class SourceRef(WireModel):
    id: Identifier
    excerpt: str


class RunContextView(WireModel):
    agent: RevisionRef
    suite: RevisionRef
    policy: RevisionRef
    config: JsonObject
    engine_version: Identifier
    trace_schema_version: VersionV1
    sources: list[SourceRef]


class EventPage(WireModel):
    items: list[TraceEvent]
    next_cursor: str | None


class ErrorResponse(WireModel):
    code: str
    message: str
    request_id: UUID
