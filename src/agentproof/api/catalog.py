"""Build manifests from immutable registry revisions."""

from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import Engine, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from agentproof.domain.contracts import (
    AgentSpec,
    AgentVersionSpec,
    ManifestAgent,
    RunManifest,
    RunRequest,
)
from agentproof.domain.errors import Conflict, InvalidInput, StorageUnavailable
from agentproof.persistence.models import (
    AgentRow,
    AgentVersionRow,
    PolicyRevisionRow,
    SuiteRevisionRow,
)
from agentproof.persistence.repositories import RegistryRepository, _record_id
from agentproof.runner.fixtures import SupportProfile, build_support_manifest, resolve_fixture
from agentproof.sdk.models import Catalog, RevisionRef, WireModel


class FixturePins(WireModel):
    agent_version_id: UUID
    suite_revision_id: UUID
    policy_revision_id: UUID


class PackagedFixtures(WireModel):
    reference: FixturePins
    faulty: FixturePins


def check_version(spec: AgentVersionSpec) -> None:
    if (
        spec.adapter_id != "support"
        or set(spec.config) - {"profile"}
        or spec.config.get("profile", "reference") not in ("reference", "faulty")
    ):
        raise InvalidInput("Unsupported fixture adapter or configuration")


def seed(registry: RegistryRepository) -> None:
    spec = AgentSpec(key="support", display_name="Synthetic support")
    try:
        agent_id = registry.register_agent(spec).id
    except Conflict:
        agent_id = registry.get_agent(_record_id("agent", spec.key)).id
    for profile in ("reference", "faulty"):
        manifest = build_support_manifest(profile)
        resolve_fixture(manifest)
        version = AgentVersionSpec(
            version=manifest.agent.version, adapter_id="support", config=manifest.agent.config
        )
        try:
            registry.register_version(agent_id, version)
        except Conflict:
            version_id = _record_id("agent-version", str(agent_id), version.version)
            if registry.get_version(version_id).spec.canonical_bytes() != version.canonical_bytes():
                raise StorageUnavailable(
                    "Built-in agent version conflicts with the registry"
                ) from None
        registry.put_suite(manifest.suite)
        registry.put_policy(manifest.policy)


def agent_key(engine: Engine, version_id: UUID) -> str:
    try:
        with Session(engine) as session:
            key = session.scalar(
                select(AgentRow.key).join(AgentVersionRow).where(AgentVersionRow.id == version_id)
            )
    except SQLAlchemyError:
        raise StorageUnavailable("Agent registry unavailable") from None
    if key is None:
        raise StorageUnavailable("Version has no registered agent")
    return key


def manifest_for(
    engine: Engine, registry: RegistryRepository, request: RunRequest | FixturePins
) -> RunManifest:
    version = registry.get_version(request.agent_version_id).spec
    check_version(version)
    base = build_support_manifest("reference")
    try:
        manifest = RunManifest(
            agent=ManifestAgent(
                **version.model_dump(),
                key=agent_key(engine, request.agent_version_id),
                adapter_revision=base.agent.adapter_revision,
                tool_schema_revisions=base.agent.tool_schema_revisions,
            ),
            suite=registry.get_suite(request.suite_revision_id).spec,
            policy=registry.get_policy(request.policy_revision_id).spec,
            engine_version=base.engine_version,
        )
    except ValidationError:
        raise InvalidInput("Registered revisions are incompatible") from None
    resolve_fixture(manifest)
    return manifest


def packaged_fixtures(engine: Engine, registry: RegistryRepository) -> PackagedFixtures:
    """Resolve only the packaged revisions, independent of any additional user registrations."""

    def pins(profile: SupportProfile) -> FixturePins:
        expected = build_support_manifest(profile)
        agent_id = _record_id("agent", expected.agent.key)
        ids = FixturePins(
            agent_version_id=_record_id("agent-version", str(agent_id), expected.agent.version),
            suite_revision_id=_record_id("suite", expected.suite.key, expected.suite.revision),
            policy_revision_id=_record_id("policy", expected.policy.key, expected.policy.revision),
        )
        if manifest_for(engine, registry, ids).canonical_bytes() != expected.canonical_bytes():
            raise StorageUnavailable("Packaged fixture registry mismatch")
        return ids

    return PackagedFixtures(reference=pins("reference"), faulty=pins("faulty"))


def get_catalog(engine: Engine) -> Catalog:
    try:
        with Session(engine) as session:
            agents = session.execute(
                select(AgentVersionRow, AgentRow.key)
                .join(AgentRow)
                .where(AgentVersionRow.adapter_id == "support")
                .order_by(AgentRow.key, AgentVersionRow.version)
            )
            versions = [
                RevisionRef(id=row.id, key=key, revision=row.version, digest=row.digest)
                for row, key in agents
            ]
            suites = [
                RevisionRef(id=row.id, key=row.key, revision=row.revision, digest=row.digest)
                for row in session.scalars(
                    select(SuiteRevisionRow).order_by(
                        SuiteRevisionRow.key, SuiteRevisionRow.revision
                    )
                )
            ]
            policies = [
                RevisionRef(id=row.id, key=row.key, revision=row.revision, digest=row.digest)
                for row in session.scalars(
                    select(PolicyRevisionRow).order_by(
                        PolicyRevisionRow.key, PolicyRevisionRow.revision
                    )
                )
            ]
            return Catalog(
                agent_versions=versions, suite_revisions=suites, policy_revisions=policies
            )
    except SQLAlchemyError:
        raise StorageUnavailable("Agent registry unavailable") from None
