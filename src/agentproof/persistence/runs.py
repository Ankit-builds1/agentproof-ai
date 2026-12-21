"""Atomically reserve runs, publish verified trace snapshots and recover orphans."""

from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal, cast
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import ColumnElement, Engine, and_, func, or_, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from agentproof.domain.canonical import bytes_digest, canonical_bytes, parse_json
from agentproof.domain.contracts import (
    MAX_CASES,
    MAX_EVENTS_PER_CASE,
    AgentVersionSpec,
    Decision,
    DecisionStatus,
    RecordedTrace,
    RunManifest,
    RunRequest,
    TraceEvent,
)
from agentproof.domain.errors import (
    AgentProofError,
    Conflict,
    InvalidInput,
    NotFound,
    StorageUnavailable,
)
from agentproof.domain.trace import ExecutionOutcome, validate_trace
from agentproof.persistence.database import SQLITE_SNAPSHOT_OPTION
from agentproof.persistence.models import AgentVersionRow
from agentproof.persistence.ownership import VolumeLock
from agentproof.persistence.repositories import RegistryRepository
from agentproof.persistence.run_models import RunDecisionRow, RunRow, RunSlotRow, TraceEventRow

type RunState = Literal["running", "finalized", "execution_error", "abandoned"]
MAX_VERDICT_RUNS = 200


@dataclass(frozen=True, slots=True)
class HistoryPage[T]:
    items: list[T]
    more: bool
    total: int
    verdicts: Counter[str] | None


def _older_than(stamp: datetime, run_id: UUID) -> ColumnElement[bool]:
    return or_(
        RunRow.created_at < stamp,
        and_(RunRow.created_at == stamp, RunRow.id < run_id),
    )


class RunnerBusy(AgentProofError):
    code = "runner_busy"


@dataclass(frozen=True, slots=True)
class RunRecord:
    id: UUID
    request_key: UUID
    state: RunState
    manifest: RunManifest
    manifest_digest: str
    trace: RecordedTrace | None
    trace_digest: str | None
    outcome: ExecutionOutcome | None
    created_at: datetime
    finished_at: datetime | None
    agent_version_id: UUID
    suite_revision_id: UUID
    policy_revision_id: UUID
    decision: Decision | None


@dataclass(frozen=True, slots=True)
class RunSummary:
    id: UUID
    state: RunState
    agent_version_id: UUID
    suite_revision_id: UUID
    policy_revision_id: UUID
    created_at: datetime
    decision_status: DecisionStatus | None


@dataclass(frozen=True, slots=True)
class Admission:
    record: RunRecord
    token: UUID | None


def _slot_for_write(session: Session) -> RunSlotRow:
    # The first statement takes SQLite's writer lock before any read/modify/write sequence.
    session.execute(update(RunSlotRow).where(RunSlotRow.id == 1).values(id=1))
    slot = session.get(RunSlotRow, 1)
    if slot is None:
        raise StorageUnavailable("Runner slot is unavailable")
    return slot


def _manifest(row: RunRow) -> RunManifest:
    try:
        if not isinstance(row.manifest_json, str):
            raise InvalidInput("Stored manifest is not text")
        data = row.manifest_json.encode("utf-8")
        if bytes_digest(data) != row.manifest_digest:
            raise InvalidInput("Manifest digest mismatch")
        manifest = RunManifest.from_json(data)
        if manifest.canonical_bytes() != data:
            raise InvalidInput("Manifest is not canonical")
        return manifest
    except (InvalidInput, UnicodeError):
        raise StorageUnavailable("Stored run manifest failed integrity verification") from None


def _read_trace(session: Session, row: RunRow, manifest: RunManifest) -> RecordedTrace | None:
    query = (
        select(TraceEventRow)
        .where(TraceEventRow.run_id == row.id)
        .order_by(TraceEventRow.position)
        .limit(MAX_CASES * MAX_EVENTS_PER_CASE + 1)
        .execution_options(yield_per=16)
    )
    events: list[TraceEvent] = []
    used = 0
    try:
        for position, stored in enumerate(session.scalars(query)):
            if not isinstance(stored.event_json, str):
                raise InvalidInput("Stored trace event is not text")
            raw = stored.event_json.encode("utf-8")
            used += len(raw) + 1
            if (
                used > RecordedTrace.byte_limit
                or len(raw) > 65536
                or position >= MAX_CASES * MAX_EVENTS_PER_CASE
                or position != stored.position
            ):
                raise InvalidInput("Stored trace exceeds its bounds or contains a position gap")
            event = TraceEvent.from_json(raw)
            if (
                event.case_id != stored.case_id
                or event.seq != stored.seq
                or event.canonical_bytes() != raw
            ):
                raise InvalidInput("Stored trace event does not match its index")
            events.append(event)
        if row.trace_digest is None:
            if events or row.seal_json is not None:
                raise InvalidInput("Run without trace digest contains trace material")
            return None
        if not isinstance(row.seal_json, str) or not events:
            raise InvalidInput("Stored trace is missing its envelope")
        trace = RecordedTrace.model_validate(
            {"events": events, "seal": parse_json(row.seal_json, max_bytes=4096)}
        )
        if (trace.seal is not None) != (row.outcome == "completed"):
            raise InvalidInput("Stored trace seal is inconsistent with execution outcome")
        validate_trace(manifest, trace)
        if bytes_digest(trace.canonical_bytes()) != row.trace_digest:
            raise InvalidInput("Trace digest mismatch")
        return trace
    except (InvalidInput, UnicodeError, ValidationError):
        raise StorageUnavailable("Stored execution trace failed integrity verification") from None


class MissingEvidenceReference(StorageUnavailable):
    code = "missing_evidence_reference"


def _check_references(
    manifest: RunManifest, trace: RecordedTrace | None, decision: Decision | None
) -> None:
    """Resolve links within the same snapshot before publishing any verdict or total."""
    if decision is None:
        return
    cases = {case.case_id for case in manifest.suite.cases}
    sources = {fact.source_id for fact in manifest.suite.reference_facts}
    positions = {(event.case_id, event.seq) for event in trace.events} if trace else set()
    for finding in decision.findings:
        if (
            (finding.case_id is not None and finding.case_id not in cases)
            or not sources.issuperset(finding.source_refs)
            or any(
                (ref.case_id, ref.seq) not in positions
                or (finding.case_id is not None and ref.case_id != finding.case_id)
                for ref in finding.event_refs
            )
        ):
            raise MissingEvidenceReference("A finding references missing evidence")


def _record(session: Session, row: RunRow) -> RunRecord:
    manifest = _manifest(row)
    trace = _read_trace(session, row, manifest)
    decision = _decision(session, row)
    _check_references(manifest, trace, decision)
    return RunRecord(
        id=row.id,
        request_key=row.request_key,
        state=cast(RunState, row.state),
        manifest=manifest,
        manifest_digest=row.manifest_digest,
        trace=trace,
        trace_digest=row.trace_digest,
        outcome=cast(ExecutionOutcome | None, row.outcome),
        created_at=row.created_at.replace(tzinfo=UTC),
        finished_at=row.finished_at.replace(tzinfo=UTC) if row.finished_at is not None else None,
        agent_version_id=row.agent_version_id,
        suite_revision_id=row.suite_revision_id,
        policy_revision_id=row.policy_revision_id,
        decision=decision,
    )


def _decision(session: Session, row: RunRow) -> Decision | None:
    stored = session.get(RunDecisionRow, row.id)
    if stored is None:
        return None
    try:
        if not isinstance(stored.decision_json, str) or row.state != "finalized":
            raise InvalidInput("Decision is not attached to a finalized run")
        data = stored.decision_json.encode("utf-8")
        if bytes_digest(data) != stored.decision_digest:
            raise InvalidInput("Decision digest mismatch")
        decision = Decision.from_json(data)
        if (
            decision.canonical_bytes() != data
            or decision.status != stored.status
            or decision.trace_digest != row.trace_digest
            or decision.manifest_digest != row.manifest_digest
            or (row.outcome != "completed" and decision.status != "incomplete")
        ):
            raise InvalidInput("Decision does not match the persisted run")
        return decision
    except (InvalidInput, UnicodeError, ValidationError):
        raise StorageUnavailable("Stored decision failed integrity verification") from None


def _assert_registry_match(session: Session, request: RunRequest, manifest: RunManifest) -> None:
    registry = RegistryRepository(session.connection())
    agent_row = session.get(AgentVersionRow, request.agent_version_id)
    if agent_row is None:
        raise NotFound("Agent version was not found")
    agent = registry.get_agent(agent_row.agent_id)
    revision = registry.get_version(request.agent_version_id)
    suite = registry.get_suite(request.suite_revision_id)
    policy = registry.get_policy(request.policy_revision_id)
    candidate = AgentVersionSpec.model_validate(
        manifest.agent.model_dump(include={"version", "adapter_id", "config"})
    )
    if (
        manifest.agent.key != agent.key
        or bytes_digest(candidate.canonical_bytes()) != revision.digest
        or bytes_digest(manifest.suite.canonical_bytes()) != suite.digest
        or bytes_digest(manifest.policy.canonical_bytes()) != policy.digest
    ):
        raise InvalidInput("Run manifest does not match the registered revisions")


class RunStore:
    def __init__(self, engine: Engine) -> None:
        if not engine.get_execution_options().get(SQLITE_SNAPSHOT_OPTION):
            raise InvalidInput("Execution storage requires an AgentProof SQLite engine")
        self._engine = engine
        self._sessions = sessionmaker(engine, expire_on_commit=False)

    @contextmanager
    def _storage(self) -> Iterator[None]:
        try:
            yield
        except SQLAlchemyError:
            raise StorageUnavailable("The runner store could not complete the operation") from None

    def reserve(self, request: RunRequest, manifest: RunManifest) -> Admission:
        raw = manifest.canonical_bytes()
        manifest = RunManifest.from_json(raw)
        request_hash = bytes_digest(request.canonical_bytes())
        manifest_hash = bytes_digest(raw)
        with self._storage(), self._sessions.begin() as session:
            slot = _slot_for_write(session)
            existing = session.scalar(
                select(RunRow).where(RunRow.request_key == request.request_key)
            )
            if existing is not None:
                if (existing.request_digest, existing.manifest_digest) != (
                    request_hash,
                    manifest_hash,
                ):
                    raise Conflict("The request key is already bound to different inputs")
                return Admission(_record(session, existing), None)
            if slot.run_id is not None:
                raise RunnerBusy("A fixture run is already active")
            _assert_registry_match(session, request, manifest)
            row = RunRow(
                id=uuid4(),
                request_key=request.request_key,
                request_digest=request_hash,
                agent_version_id=request.agent_version_id,
                suite_revision_id=request.suite_revision_id,
                policy_revision_id=request.policy_revision_id,
                manifest_json=raw.decode("utf-8"),
                manifest_digest=manifest_hash,
                ownership_token=uuid4(),
                state="running",
                created_at=datetime.now(UTC),
            )
            session.add(row)
            session.flush()
            slot.run_id = row.id
            slot.ownership_token = row.ownership_token
            return Admission(_record(session, row), row.ownership_token)

    def get(self, run_id: UUID) -> RunRecord:
        with self._storage(), self._sessions() as session:
            row = session.get(RunRow, run_id)
            if row is None:
                raise NotFound("Execution was not found")
            return _record(session, row)

    def find_request(self, request: RunRequest) -> RunRecord | None:
        request_hash = bytes_digest(request.canonical_bytes())
        with self._storage(), self._sessions() as session:
            row = session.scalar(select(RunRow).where(RunRow.request_key == request.request_key))
            if row is None:
                return None
            if row.request_digest != request_hash:
                raise Conflict("The request key is already bound to different inputs")
            return _record(session, row)

    def list_runs(
        self, limit: int, before: tuple[datetime, UUID] | None = None
    ) -> list[RunSummary]:
        if not 1 <= limit <= 101:
            raise InvalidInput("Invalid run page size")
        query = (
            select(
                RunRow.id,
                RunRow.state,
                RunRow.agent_version_id,
                RunRow.suite_revision_id,
                RunRow.policy_revision_id,
                RunRow.created_at,
                RunDecisionRow.status,
            )
            .outerjoin(RunDecisionRow, RunDecisionRow.run_id == RunRow.id)
            .order_by(RunRow.created_at.desc(), RunRow.id.desc())
            .limit(limit)
        )
        if before is not None:
            query = query.where(_older_than(*before))
        with self._storage(), self._sessions() as session:
            summaries: list[RunSummary] = []
            for (
                run_id,
                state,
                version_id,
                suite_id,
                policy_id,
                created_at,
                status,
            ) in session.execute(query):
                decision_status = None
                if status is not None:
                    row = session.get(RunRow, run_id)
                    if row is None:
                        raise StorageUnavailable("Run summary evidence is unavailable")
                    decision = _record(session, row).decision
                    if decision is None:
                        raise StorageUnavailable("Run summary decision is unavailable")
                    decision_status = decision.status
                summaries.append(
                    RunSummary(
                        run_id,
                        cast(RunState, state),
                        version_id,
                        suite_id,
                        policy_id,
                        created_at.replace(tzinfo=UTC),
                        decision_status,
                    )
                )
            return summaries

    def history[T](
        self,
        limit: int,
        before: tuple[datetime, UUID] | None,
        totals: bool,
        project: Callable[[RunRecord], T],
    ) -> HistoryPage[T]:
        """Page and count within one snapshot without retaining historical traces."""
        if not 1 <= limit <= 25:
            raise InvalidInput("Invalid history page size")
        query = select(RunRow.id).order_by(RunRow.created_at.desc(), RunRow.id.desc())
        if before is not None:
            query = query.where(_older_than(*before))
        with self._storage(), self._sessions() as session:
            total = session.scalar(select(func.count()).select_from(RunRow))
            if total is None:
                raise StorageUnavailable("Run count unavailable")
            ids = session.scalars(query.limit(limit + 1)).all()
            visible = ids[:limit]
            verdicts: Counter[str] | None = None
            if totals and total <= MAX_VERDICT_RUNS:
                verdicts = Counter()
                rows = select(RunRow).limit(MAX_VERDICT_RUNS)
            else:
                rows = select(RunRow).where(RunRow.id.in_(visible))
            items: dict[UUID, T] = {}
            for row in session.scalars(rows.execution_options(yield_per=1)):
                record = _record(session, row)
                if verdicts is not None:
                    verdicts[record.decision.status if record.decision else "undecided"] += 1
                if row.id in visible:
                    items[row.id] = project(record)
            if len(items) != len(visible) or (verdicts is not None and verdicts.total() != total):
                raise StorageUnavailable("Inconsistent run history snapshot")
            return HistoryPage([items[key] for key in visible], len(ids) > limit, total, verdicts)

    def finish(
        self,
        run_id: UUID,
        token: UUID,
        outcome: ExecutionOutcome,
        trace: RecordedTrace | None,
        *,
        decision: Decision | None = None,
    ) -> RunRecord:
        if (trace is not None and trace.seal is not None) != (outcome == "completed"):
            raise InvalidInput("Execution outcome does not agree with the supplied trace seal")
        if trace is not None:
            data = trace.canonical_bytes()
            trace = RecordedTrace.from_json(data)
            if not trace.events:
                raise InvalidInput("Empty execution evidence has no trace snapshot")
            digest = bytes_digest(data)
        else:
            digest = None
        decision_raw = decision.canonical_bytes() if decision is not None else None
        if decision_raw is not None:
            decision = Decision.from_json(decision_raw)
            if (
                digest is None
                or decision.trace_digest != digest
                or (outcome != "completed" and decision.status != "incomplete")
            ):
                raise InvalidInput("Decision does not match the supplied execution evidence")
        for attempt in range(2):
            try:
                self._finish(run_id, token, outcome, trace, digest, decision_raw)
            except SQLAlchemyError:
                # The driver may report failure before or after committing the transaction.
                with self._storage(), self._sessions() as session:
                    previous = session.get(RunRow, run_id)
                    if previous is not None and self._matches(
                        session, previous, token, outcome, digest, decision_raw
                    ):
                        return _record(session, previous)
                    slot = session.get(RunSlotRow, 1)
                    if (
                        attempt != 0
                        or previous is None
                        or previous.state != "running"
                        or previous.ownership_token != token
                        or slot is None
                        or (slot.run_id, slot.ownership_token) != (run_id, token)
                    ):
                        raise StorageUnavailable(
                            "The runner store could not finalize execution"
                        ) from None
            else:
                break
        return self.get(run_id)

    @staticmethod
    def _matches(
        session: Session,
        row: RunRow,
        token: UUID,
        outcome: ExecutionOutcome,
        digest: str | None,
        decision_raw: bytes | None,
    ) -> bool:
        if not (
            row.state in {"finalized", "execution_error"}
            and row.ownership_token == token
            and row.outcome == outcome
            and row.trace_digest == digest
        ):
            return False
        stored = _decision(session, row)
        return (stored.canonical_bytes() if stored is not None else None) == decision_raw

    def _finish(
        self,
        run_id: UUID,
        token: UUID,
        outcome: ExecutionOutcome,
        trace: RecordedTrace | None,
        digest: str | None,
        decision_raw: bytes | None,
    ) -> None:
        with self._sessions.begin() as session:
            slot = _slot_for_write(session)
            row = session.get(RunRow, run_id)
            if row is None:
                raise NotFound("Execution was not found")
            if self._matches(session, row, token, outcome, digest, decision_raw):
                return
            if (
                row.state != "running"
                or row.ownership_token != token
                or slot.run_id != run_id
                or slot.ownership_token != token
            ):
                raise Conflict("Execution reservation is not owned by this worker")
            manifest = _manifest(row)
            if trace is not None:
                validate_trace(manifest, trace)
                session.add_all(
                    [
                        TraceEventRow(
                            run_id=run_id,
                            case_id=event.case_id,
                            seq=event.seq,
                            position=position,
                            event_json=canonical_bytes(
                                event.model_dump(mode="python"),
                                max_bytes=65536,
                            ).decode("utf-8"),
                        )
                        for position, event in enumerate(trace.events)
                    ]
                )
                row.seal_json = canonical_bytes(
                    [count.model_dump() for count in trace.seal]
                    if trace.seal is not None
                    else None,
                    max_bytes=4096,
                ).decode("utf-8")
            if decision_raw is not None:
                decision = Decision.from_json(decision_raw)
                if decision.manifest_digest != row.manifest_digest:
                    raise InvalidInput("Decision does not match the reserved manifest")
                _check_references(manifest, trace, decision)
                session.add(
                    RunDecisionRow(
                        run_id=run_id,
                        status=decision.status,
                        decision_digest=bytes_digest(decision_raw),
                        decision_json=decision_raw.decode("utf-8"),
                    )
                )
            row.trace_digest = digest
            row.outcome = outcome
            row.state = "finalized" if trace is not None else "execution_error"
            row.finished_at = datetime.now(UTC)
            slot.run_id = None
            slot.ownership_token = None

    def recover_interrupted(self, owner: VolumeLock) -> int:
        if not owner.holds(self._engine):
            raise StorageUnavailable("Recovery requires exclusive runner volume ownership")
        with self._storage(), self._sessions.begin() as session:
            slot = _slot_for_write(session)
            running = list(
                session.scalars(select(RunRow).where(RunRow.state == "running").limit(2))
            )
            if not running and slot.run_id is None:
                return 0
            if len(running) != 1 or (slot.run_id, slot.ownership_token) != (
                running[0].id,
                running[0].ownership_token,
            ):
                raise StorageUnavailable("Interrupted run and slot ownership are inconsistent")
            row = running[0]
            row.state = "abandoned"
            row.finished_at = datetime.now(UTC)
            slot.run_id = None
            slot.ownership_token = None
            return 1
