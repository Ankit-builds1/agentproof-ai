"""Transactions and verified snapshots for registry inputs."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import ValidationError
from sqlalchemy import Connection, Engine
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from agentproof.domain.canonical import bytes_digest, canonical_bytes, parse_json
from agentproof.domain.contracts import (
    CONFIG_BYTES,
    AgentSpec,
    AgentVersionSpec,
    Contract,
    PolicyRevision,
    SuiteRevision,
)
from agentproof.domain.errors import Conflict, InvalidInput, NotFound, StorageUnavailable
from agentproof.persistence.models import (
    AgentRow,
    AgentVersionRow,
    PolicyRevisionRow,
    ScenarioRow,
    SuiteRevisionRow,
)

ID_NAMESPACE = uuid5(NAMESPACE_URL, "https://github.com/Ankit-builds1/agentproof-ai/registry/v1")


@dataclass(frozen=True, slots=True)
class AgentRef:
    id: UUID
    key: str
    display_name: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class StoredRevision[Spec: Contract]:
    id: UUID
    digest: str
    spec: Spec


def _record_id(kind: str, *key: str) -> UUID:
    return uuid5(ID_NAMESPACE, "/".join((kind, *key)))


def _verify_digest(data: bytes, digest: str) -> None:
    if bytes_digest(data) != digest:
        raise StorageUnavailable("Stored revision failed its digest check")


def _agent_ref(row: AgentRow) -> AgentRef:
    return AgentRef(row.id, row.key, row.display_name, row.created_at.replace(tzinfo=UTC))


class RegistryRepository:
    def __init__(self, engine: Engine | Connection) -> None:
        self._sessions = sessionmaker(engine, expire_on_commit=False)

    @contextmanager
    def _storage(self) -> Iterator[None]:
        try:
            yield
        except SQLAlchemyError:
            raise StorageUnavailable("The registry could not complete the operation") from None

    def register_agent(self, spec: AgentSpec) -> AgentRef:
        spec = AgentSpec.from_json(spec.canonical_bytes())
        row = AgentRow(
            id=_record_id("agent", spec.key),
            key=spec.key,
            display_name=spec.display_name,
            created_at=datetime.now(UTC),
        )
        with self._storage():
            try:
                with self._sessions.begin() as session:
                    session.add(row)
            except IntegrityError:
                raise Conflict("An agent with that key already exists") from None
        return _agent_ref(row)

    def get_agent(self, agent_id: UUID) -> AgentRef:
        with self._storage(), self._sessions() as session:
            row = session.get(AgentRow, agent_id)
            if row is None:
                raise NotFound("Agent was not found")
            return _agent_ref(row)

    def register_version(
        self, agent_id: UUID, spec: AgentVersionSpec
    ) -> StoredRevision[AgentVersionSpec]:
        data = spec.canonical_bytes()
        spec = AgentVersionSpec.from_json(data)
        row = AgentVersionRow(
            id=_record_id("agent-version", str(agent_id), spec.version),
            agent_id=agent_id,
            version=spec.version,
            adapter_id=spec.adapter_id,
            config_json=canonical_bytes(spec.config, max_bytes=CONFIG_BYTES).decode("utf-8"),
            digest=bytes_digest(data),
        )
        with self._storage():
            try:
                with self._sessions.begin() as session:
                    session.add(row)
            except IntegrityError:
                self.get_agent(agent_id)
                raise Conflict("That agent version already exists") from None
        return StoredRevision(row.id, row.digest, spec)

    def get_version(self, version_id: UUID) -> StoredRevision[AgentVersionSpec]:
        with self._storage(), self._sessions() as session:
            row = session.get(AgentVersionRow, version_id)
            if row is None:
                raise NotFound("Agent version was not found")
            try:
                config = parse_json(row.config_json, max_bytes=CONFIG_BYTES)
                spec = AgentVersionSpec.model_validate(
                    {"version": row.version, "adapter_id": row.adapter_id, "config": config}
                )
                _verify_digest(spec.canonical_bytes(), row.digest)
            except (InvalidInput, ValidationError):
                raise StorageUnavailable("Stored agent version has invalid data") from None
            return StoredRevision(row.id, row.digest, spec)

    def put_suite(self, spec: SuiteRevision) -> StoredRevision[SuiteRevision]:
        data = spec.canonical_bytes()
        spec = SuiteRevision.from_json(data)
        row = SuiteRevisionRow(
            id=_record_id("suite", spec.key, spec.revision),
            key=spec.key,
            revision=spec.revision,
            snapshot_json=data.decode("utf-8"),
            digest=bytes_digest(data),
            scenarios=[
                ScenarioRow(case_id=case.case_id, position=position)
                for position, case in enumerate(spec.cases)
            ],
        )
        with self._storage():
            try:
                with self._sessions.begin() as session:
                    session.add(row)
            except IntegrityError:
                stored = self.get_suite(row.id)
                if stored.digest != row.digest:
                    raise Conflict("That suite revision already has different content") from None
                return stored
        return StoredRevision(row.id, row.digest, spec)

    def get_suite(self, revision_id: UUID) -> StoredRevision[SuiteRevision]:
        with self._storage(), self._sessions() as session:
            row = session.get(SuiteRevisionRow, revision_id)
            if row is None:
                raise NotFound("Suite revision was not found")
            spec = self._read_snapshot(SuiteRevision, row.snapshot_json, row.digest)
            projected = [(scenario.position, scenario.case_id) for scenario in row.scenarios]
            if projected != list(enumerate(case.case_id for case in spec.cases)):
                raise StorageUnavailable("Stored suite case order does not match its snapshot")
            return StoredRevision(row.id, row.digest, spec)

    def put_policy(self, spec: PolicyRevision) -> StoredRevision[PolicyRevision]:
        data = spec.canonical_bytes()
        spec = PolicyRevision.from_json(data)
        row = PolicyRevisionRow(
            id=_record_id("policy", spec.key, spec.revision),
            key=spec.key,
            revision=spec.revision,
            snapshot_json=data.decode("utf-8"),
            digest=bytes_digest(data),
        )
        with self._storage():
            try:
                with self._sessions.begin() as session:
                    session.add(row)
            except IntegrityError:
                stored = self.get_policy(row.id)
                if stored.digest != row.digest:
                    raise Conflict("That policy revision already has different content") from None
                return stored
        return StoredRevision(row.id, row.digest, spec)

    def get_policy(self, revision_id: UUID) -> StoredRevision[PolicyRevision]:
        with self._storage(), self._sessions() as session:
            row = session.get(PolicyRevisionRow, revision_id)
            if row is None:
                raise NotFound("Policy revision was not found")
            spec = self._read_snapshot(PolicyRevision, row.snapshot_json, row.digest)
            return StoredRevision(row.id, row.digest, spec)

    @staticmethod
    def _read_snapshot[Spec: Contract](contract: type[Spec], raw: str, digest: str) -> Spec:
        try:
            data = raw.encode("utf-8")
            _verify_digest(data, digest)
            spec = contract.from_json(data)
            if spec.canonical_bytes() != data:
                raise StorageUnavailable("Stored revision is not canonical")
        except (InvalidInput, UnicodeError):
            raise StorageUnavailable("Stored revision has invalid data") from None
        return spec
