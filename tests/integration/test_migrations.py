from uuid import uuid4

import pytest
from alembic import command
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError


def test_fresh_migration_matches_models_and_repeated_upgrade_keeps_rows(database):
    from agentproof.domain.contracts import AgentSpec
    from agentproof.persistence.database import create_sqlite_engine
    from agentproof.persistence.repositories import RegistryRepository

    config, url = database
    command.upgrade(config, "head")
    engine = create_sqlite_engine(url)
    repo = RegistryRepository(engine)
    agent = repo.register_agent(AgentSpec(key="support", display_name="Synthetic support"))
    command.upgrade(config, "head")
    command.check(config)
    assert repo.get_agent(agent.id) == agent
    assert set(inspect(engine).get_table_names()) == {
        "agent",
        "agent_version",
        "alembic_version",
        "eval_run",
        "policy_revision",
        "run_decision",
        "run_slot",
        "scenario",
        "suite_revision",
        "trace_event",
    }
    engine.dispose()


def test_database_enforces_foreign_keys_and_revision_immutability(database):
    from agentproof.domain.contracts import AgentSpec, AgentVersionSpec
    from agentproof.persistence.database import create_sqlite_engine
    from agentproof.persistence.models import AgentVersionRow
    from agentproof.persistence.repositories import RegistryRepository

    config, url = database
    command.upgrade(config, "head")
    engine = create_sqlite_engine(url)
    with engine.connect() as connection:
        assert connection.scalar(text("PRAGMA foreign_keys")) == 1
        assert connection.scalar(text("PRAGMA journal_mode")) == "wal"
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            AgentVersionRow.__table__.insert().values(
                id=uuid4(),
                agent_id=uuid4(),
                version="1",
                adapter_id="support",
                config_json="{}",
                digest="sha256:" + "0" * 64,
            )
        )
    repo = RegistryRepository(engine)
    agent = repo.register_agent(AgentSpec(key="support", display_name="Synthetic support"))
    repo.register_version(agent.id, AgentVersionSpec(version="1", adapter_id="support", config={}))
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(text("UPDATE agent_version SET config_json = '[]'"))
    engine.dispose()


def test_initial_revision_can_downgrade_and_upgrade_on_disposable_database(database):
    from agentproof.persistence.database import create_sqlite_engine

    config, url = database
    command.upgrade(config, "head")
    command.downgrade(config, "base")
    engine = create_sqlite_engine(url)
    assert set(inspect(engine).get_table_names()) == {"alembic_version"}
    command.upgrade(config, "head")
    assert "agent_version" in inspect(engine).get_table_names()
    engine.dispose()


def test_run_migration_upgrades_registry_in_place(database):
    from agentproof.domain.contracts import AgentSpec
    from agentproof.persistence.database import create_sqlite_engine
    from agentproof.persistence.repositories import RegistryRepository

    config, url = database
    command.upgrade(config, "0001_registry")
    engine = create_sqlite_engine(url)
    registry = RegistryRepository(engine)
    agent = registry.register_agent(AgentSpec(key="support", display_name="Synthetic support"))
    command.upgrade(config, "head")
    assert registry.get_agent(agent.id) == agent
    assert "trace_event" in inspect(engine).get_table_names()
    engine.dispose()


@pytest.mark.parametrize("url", ["invalid", "postgresql:///demo", "sqlite:///test?uri=true"])
def test_registry_rejects_unsupported_database_locations(url):
    from agentproof.domain.errors import InvalidInput
    from agentproof.persistence.database import create_sqlite_engine

    with pytest.raises(InvalidInput):
        create_sqlite_engine(url)
