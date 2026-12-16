from threading import Event
from time import monotonic, sleep
from uuid import uuid4

import pytest
from alembic import command
from sqlalchemy import event, text
from sqlalchemy.exc import OperationalError

from agentproof.application import service as lifecycle
from agentproof.domain.contracts import AgentSpec, AgentVersionSpec, RunRequest
from agentproof.domain.errors import Conflict, StorageUnavailable
from agentproof.domain.evaluation import evaluate
from agentproof.persistence.database import create_sqlite_engine
from agentproof.persistence.repositories import RegistryRepository
from agentproof.persistence.runs import RunnerBusy, RunStore


@pytest.fixture
def registered(database, support_manifest):
    config, url = database
    command.upgrade(config, "head")
    engine = create_sqlite_engine(url)
    registry = RegistryRepository(engine)
    agent = registry.register_agent(AgentSpec(key="support", display_name="Synthetic support"))
    version = AgentVersionSpec.model_validate(
        support_manifest.agent.model_dump(include={"version", "adapter_id", "config"})
    )
    request = RunRequest(
        request_key=uuid4(),
        agent_version_id=registry.register_version(agent.id, version).id,
        suite_revision_id=registry.put_suite(support_manifest.suite).id,
        policy_revision_id=registry.put_policy(support_manifest.policy).id,
    )
    yield engine, request, support_manifest
    engine.dispose()


def _wait(service, run_id):
    deadline = monotonic() + 10
    while monotonic() < deadline:
        record = service.get(run_id)
        if record.state != "running":
            return record
        sleep(0.025)
    pytest.fail("Background fixture did not finalize")


def test_durable_async_admission_and_decision_are_idempotent(registered, monkeypatch):
    engine, request, manifest = registered
    started, proceed = Event(), Event()
    supervise = lifecycle.supervise

    def controlled(*args, **kwargs):
        started.set()
        assert proceed.wait(8)
        return supervise(*args, **kwargs)

    monkeypatch.setattr(lifecycle, "supervise", controlled)
    service = lifecycle.LocalRunService(engine)
    assert not service.ready
    with service:
        try:
            assert service.ready
            admitted = service.submit(request, manifest)
            assert started.wait(3)
            assert admitted.state == "running"
            assert RunStore(engine).get(admitted.id).state == "running"
            assert service.submit(request, manifest) == admitted
            with pytest.raises(RunnerBusy):
                service.submit(request.model_copy(update={"request_key": uuid4()}), manifest)
            with pytest.raises(Conflict):
                service.submit(request.model_copy(update={"agent_version_id": uuid4()}), manifest)
        finally:
            proceed.set()
        terminal = _wait(service, admitted.id)
        assert terminal.trace is not None
        assert terminal.decision == evaluate(manifest, terminal.trace)
        assert terminal.decision.status == "pass"
        assert service.submit(request, manifest) == terminal
    with lifecycle.LocalRunService(engine) as reopened:
        assert reopened.get(admitted.id) == terminal


def test_recovery_preserves_abandoned_request_and_keyset_pages(registered):
    engine, request, manifest = registered
    interrupted = RunStore(engine).reserve(request, manifest).record
    with lifecycle.LocalRunService(engine) as service:
        abandoned = service.submit(request, manifest)
        assert abandoned.id == interrupted.id and abandoned.state == "abandoned"
        assert abandoned.decision is None
        another = service.submit(request.model_copy(update={"request_key": uuid4()}), manifest)
        finalized = _wait(service, another.id)
        page = service.list_runs(1)
        assert page[0].id == finalized.id and page[0].decision_status == "pass"
        following = service.list_runs(1, (page[0].created_at, page[0].id))
        assert following[0].id == abandoned.id and following[0].decision_status is None
        assert service.list_runs(1, (following[0].created_at, following[0].id)) == []


@pytest.mark.parametrize(
    "corruption",
    [
        "UPDATE run_decision SET decision_json = '{}'",
        "UPDATE run_decision SET status = 'block'",
        "UPDATE trace_event SET event_json = '{}'",
    ],
)
def test_corrupted_evidence_cannot_be_listed_as_finalized(registered, corruption):
    engine, request, manifest = registered
    with lifecycle.LocalRunService(engine) as service:
        record = _wait(service, service.submit(request, manifest).id)
        assert record.decision is not None
        with engine.begin() as connection:
            connection.execute(text(corruption))
        with pytest.raises(StorageUnavailable):
            service.get(record.id)
        with pytest.raises(StorageUnavailable):
            service.list_runs(1)


def test_failed_decision_write_cannot_publish_partial_evidence(registered):
    engine, request, manifest = registered

    def fail_decision_write(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO run_decision "):
            raise OperationalError("Synthetic decision storage failure", {}, RuntimeError())

    event.listen(engine, "before_cursor_execute", fail_decision_write)
    try:
        with lifecycle.LocalRunService(engine) as service:
            admitted = service.submit(request, manifest)
            deadline = monotonic() + 10
            while service.ready and monotonic() < deadline:
                sleep(0.025)
            assert not service.ready
            assert service.get(admitted.id).state == "running"
            with engine.connect() as connection:
                assert connection.scalar(text("SELECT count(*) FROM trace_event")) == 0
                assert connection.scalar(text("SELECT count(*) FROM run_decision")) == 0
    finally:
        event.remove(engine, "before_cursor_execute", fail_decision_write)
    with lifecycle.LocalRunService(engine) as recovered:
        abandoned = recovered.submit(request, manifest)
        assert abandoned.id == admitted.id and abandoned.state == "abandoned"
        assert abandoned.trace is None and abandoned.decision is None
