from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import pytest
from alembic import command
from sqlalchemy import text


def test_two_versions_round_trip_with_stable_ids_and_digests(database):
    from agentproof.domain.contracts import AgentSpec, AgentVersionSpec
    from agentproof.persistence.database import create_sqlite_engine
    from agentproof.persistence.repositories import RegistryRepository

    config, url = database
    command.upgrade(config, "head")
    engine = create_sqlite_engine(url)
    repo = RegistryRepository(engine)
    agent = repo.register_agent(AgentSpec(key="support", display_name="Synthetic support"))
    reference = repo.register_version(
        agent.id,
        AgentVersionSpec(version="1", adapter_id="support", config={"strict": True}),
    )
    candidate = repo.register_version(
        agent.id,
        AgentVersionSpec(version="2", adapter_id="support", config={"strict": False}),
    )
    engine.dispose()

    reopened = create_sqlite_engine(url)
    reader = RegistryRepository(reopened)
    assert reader.get_agent(agent.id) == agent
    assert reader.get_version(reference.id) == reference
    assert reader.get_version(candidate.id) == candidate
    assert reference.digest != candidate.digest
    reopened.dispose()


def test_immutable_duplicate_version_preserves_the_original(database):
    from agentproof.domain.contracts import AgentSpec, AgentVersionSpec
    from agentproof.domain.errors import Conflict, NotFound
    from agentproof.persistence.database import create_sqlite_engine
    from agentproof.persistence.repositories import RegistryRepository

    config, url = database
    command.upgrade(config, "head")
    engine = create_sqlite_engine(url)
    repo = RegistryRepository(engine)
    agent = repo.register_agent(AgentSpec(key="support", display_name="Synthetic support"))
    original = AgentVersionSpec(version="1", adapter_id="support", config={})
    stored = repo.register_version(agent.id, original)
    with pytest.raises(Conflict):
        repo.register_version(
            agent.id, AgentVersionSpec(version="1", adapter_id="support", config={"changed": True})
        )
    assert repo.get_version(stored.id) == stored
    with pytest.raises(Conflict):
        repo.register_agent(AgentSpec(key="support", display_name="Duplicate"))
    with pytest.raises(NotFound):
        repo.register_version(uuid4(), original)
    engine.dispose()


@pytest.mark.filterwarnings("error:Pydantic serializer warnings")
def test_registry_revalidates_nested_config_mutations_before_writing(database):
    from agentproof.domain.contracts import AgentSpec, AgentVersionSpec
    from agentproof.domain.errors import InvalidInput
    from agentproof.persistence.database import create_sqlite_engine
    from agentproof.persistence.repositories import RegistryRepository

    config, url = database
    command.upgrade(config, "head")
    engine = create_sqlite_engine(url)
    repo = RegistryRepository(engine)
    agent = repo.register_agent(AgentSpec(key="support", display_name="Synthetic support"))
    spec = AgentVersionSpec(version="1", adapter_id="support", config={"temperature_milli": 150})
    spec.config["temperature_milli"] = 1.5
    with pytest.raises(InvalidInput):
        repo.register_version(agent.id, spec)

    spec.config["temperature_milli"] = 150
    assert repo.register_version(agent.id, spec).spec.config["temperature_milli"] == 150
    engine.dispose()


def test_seed_suite_and_policy_are_idempotent_and_immutable(database):
    from agentproof.domain.contracts import PolicyRevision, SuiteRevision
    from agentproof.domain.errors import Conflict
    from agentproof.persistence.database import create_sqlite_engine
    from agentproof.persistence.repositories import RegistryRepository

    config, url = database
    command.upgrade(config, "head")
    engine = create_sqlite_engine(url)
    repo = RegistryRepository(engine)
    fixtures = Path(__file__).resolve().parents[1] / "fixtures" / "registry"
    suite = SuiteRevision.from_json((fixtures / "support-suite.json").read_bytes())
    policy = PolicyRevision.from_json((fixtures / "support-policy.json").read_bytes())
    stored_suite = repo.put_suite(suite)
    stored_policy = repo.put_policy(policy)
    assert repo.put_suite(suite) == repo.get_suite(stored_suite.id) == stored_suite
    assert repo.put_policy(policy) == repo.get_policy(stored_policy.id) == stored_policy
    with pytest.raises(Conflict):
        repo.put_policy(policy.model_copy(update={"threshold_bps": 9999}))
    engine.dispose()


def test_repeated_suite_import_detects_missing_case_projection(database):
    from agentproof.domain.contracts import SuiteRevision
    from agentproof.domain.errors import StorageUnavailable
    from agentproof.persistence.database import create_sqlite_engine
    from agentproof.persistence.repositories import RegistryRepository

    config, url = database
    command.upgrade(config, "head")
    engine = create_sqlite_engine(url)
    registry = RegistryRepository(engine)
    fixture = Path(__file__).resolve().parents[1] / "fixtures" / "registry" / "support-suite.json"
    spec = SuiteRevision.from_json(fixture.read_bytes())
    stored = registry.put_suite(spec)
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM scenario WHERE position = 0"))
    with pytest.raises(StorageUnavailable):
        registry.get_suite(stored.id)
    with pytest.raises(StorageUnavailable):
        registry.put_suite(spec)
    engine.dispose()


def test_concurrent_policy_imports_return_one_revision(database):
    from agentproof.domain.contracts import PolicyRevision
    from agentproof.persistence.database import create_sqlite_engine
    from agentproof.persistence.repositories import RegistryRepository

    config, url = database
    command.upgrade(config, "head")
    engine = create_sqlite_engine(url)
    registry = RegistryRepository(engine)
    fixture = Path(__file__).resolve().parents[1] / "fixtures" / "registry" / "support-policy.json"
    spec = PolicyRevision.from_json(fixture.read_bytes())
    ready = Barrier(2)

    def put_policy():
        ready.wait(timeout=5)
        return registry.put_policy(spec)

    with ThreadPoolExecutor(max_workers=2) as workers:
        imports = [workers.submit(put_policy) for _ in range(2)]
        results = [result.result(timeout=10) for result in imports]
    assert results[0] == results[1] == registry.get_policy(results[0].id)
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM policy_revision")) == 1
    engine.dispose()


def test_registry_does_not_return_an_agent_version_with_a_mismatched_digest(database):
    from agentproof.domain.contracts import AgentSpec
    from agentproof.domain.errors import StorageUnavailable
    from agentproof.persistence.database import create_sqlite_engine
    from agentproof.persistence.models import AgentVersionRow
    from agentproof.persistence.repositories import RegistryRepository

    config, url = database
    command.upgrade(config, "head")
    engine = create_sqlite_engine(url)
    registry = RegistryRepository(engine)
    agent = registry.register_agent(AgentSpec(key="support", display_name="Synthetic support"))
    version_id = uuid4()
    with engine.begin() as connection:
        connection.execute(
            AgentVersionRow.__table__.insert().values(
                id=version_id,
                agent_id=agent.id,
                version="1",
                adapter_id="support",
                config_json="{}",
                digest="sha256:" + "0" * 64,
            )
        )
    with pytest.raises(StorageUnavailable, match="digest"):
        registry.get_version(version_id)
    engine.dispose()
