import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic
from uuid import uuid4

import pytest
from alembic import command
from sqlalchemy import text

from agentproof.domain.canonical import bytes_digest
from agentproof.domain.contracts import (
    AgentSpec,
    AgentVersionSpec,
    PolicyRevision,
    RecordedTrace,
    RunRequest,
    SuiteRevision,
)
from agentproof.domain.errors import Conflict, InvalidInput, StorageUnavailable
from agentproof.persistence.database import create_sqlite_engine
from agentproof.persistence.repositories import RegistryRepository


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


def test_service_stores_deterministic_redacted_trace_and_reuses_idempotent_run(registered):
    from agentproof.application.service import LocalRunService

    engine, request, manifest = registered
    with LocalRunService(engine) as service:
        run = service.run(request, manifest)
        assert run.state == "finalized"
        assert run.outcome == "completed"
        assert run.trace is not None and run.trace.seal is not None
        canonical = run.trace.canonical_bytes()
        assert run.trace_digest == bytes_digest(canonical)
        assert RecordedTrace.from_json(canonical) == run.trace
        assert b"tool_denied" in canonical
        assert b"fixture-private" not in canonical
        assert service.run(request, manifest).id == run.id
        second = service.run(request.model_copy(update={"request_key": uuid4()}), manifest)
        assert second.id != run.id and second.trace_digest == run.trace_digest


@pytest.mark.parametrize("revision_kind", ["suite", "policy"])
def test_service_rejects_unreviewed_fixture_revisions(registered, revision_kind):
    from agentproof.application.service import LocalRunService

    engine, request, manifest = registered
    registry = RegistryRepository(engine)
    if revision_kind == "suite":
        suite = SuiteRevision.model_validate(
            {**manifest.suite.model_dump(), "cases": manifest.suite.cases[:1]}
        )
        modified = manifest.model_copy(update={"suite": suite})
        custom = suite.model_copy(update={"revision": "unreviewed"})
        registered_custom = manifest.model_copy(update={"suite": custom})
        custom_request = request.model_copy(
            update={"suite_revision_id": registry.put_suite(custom).id}
        )
    else:
        policy = PolicyRevision.model_validate({**manifest.policy.model_dump(), "threshold_bps": 0})
        modified = manifest.model_copy(update={"policy": policy})
        custom = policy.model_copy(update={"revision": "unreviewed"})
        registered_custom = manifest.model_copy(update={"policy": custom})
        custom_request = request.model_copy(
            update={"policy_revision_id": registry.put_policy(custom).id}
        )

    with LocalRunService(engine) as service:
        with pytest.raises(InvalidInput, match=f"{revision_kind} revision"):
            service.run(custom_request, registered_custom)
        with pytest.raises(InvalidInput, match=f"{revision_kind} revision"):
            service.run(request, modified)
        assert service.run(request, manifest).outcome == "completed"


def test_cancellation_and_recovery_keep_execution_states_distinct(registered):
    from agentproof.application.service import LocalRunService
    from agentproof.persistence.runs import RunStore

    engine, request, manifest = registered
    interrupted = RunStore(engine).reserve(request, manifest)
    with LocalRunService(engine) as service:
        recovered = service.get(interrupted.record.id)
        assert recovered.state == "abandoned"
        assert recovered.trace is None
        cancel = Event()
        cancel.set()
        other = request.model_copy(update={"request_key": uuid4()})
        cancelled = service.run(other, manifest, cancel=cancel)
        assert cancelled.outcome == "cancelled"
        assert cancelled.state == "execution_error"


def test_ownership_token_cannot_finish_a_different_reservation(registered):
    from agentproof.persistence.runs import RunStore

    engine, request, manifest = registered
    store = RunStore(engine)
    admission = store.reserve(request, manifest)
    with pytest.raises(Conflict):
        store.finish(admission.record.id, uuid4(), "fixture_error", None)
    assert store.get(admission.record.id).state == "running"


def test_persistence_failure_stops_admission_until_recovery(registered, monkeypatch):
    from agentproof.application.service import LocalRunService
    from agentproof.persistence.runs import RunStore

    engine, request, manifest = registered

    def write_failed(*args, **kwargs):
        raise StorageUnavailable("synthetic persistence failure")

    with monkeypatch.context() as patch:
        patch.setattr(RunStore, "finish", write_failed)
        with LocalRunService(engine) as service, pytest.raises(StorageUnavailable):
            try:
                service.run(request, manifest)
            finally:
                with pytest.raises(StorageUnavailable, match="unavailable"):
                    service.run(request.model_copy(update={"request_key": uuid4()}), manifest)
    with LocalRunService(engine) as service:
        assert service.run(request, manifest).state == "abandoned"


def test_hard_timeout_reaps_worker_and_preserves_safe_prefix(support_manifest, monkeypatch):
    from agentproof.runner import supervisor

    program = (
        'print(\'{"case_id":"return-window","seq":0,"event_type":"case_started","facts":{}}\','
        " flush=True); import time; time.sleep(30)"
    )
    monkeypatch.setattr(supervisor, "_WORKER", (sys.executable, "-I", "-c", program))
    processes = []
    popen = supervisor.subprocess.Popen

    def observe_worker(*args, **kwargs):
        process = popen(*args, **kwargs)
        processes.append(process)
        return process

    monkeypatch.setattr(supervisor.subprocess, "Popen", observe_worker)
    start = monotonic()
    result = supervisor.supervise(support_manifest, timeout_seconds=1.5)
    assert monotonic() - start < 8
    assert len(processes) == 1 and processes[0].poll() is not None
    assert result.outcome == "timed_out"
    assert result.trace is not None and result.trace.seal is None
    assert len(result.trace.events) == 1


@pytest.mark.parametrize(
    ("tail", "outcome"),
    [
        ("raise RuntimeError('fixture-private')", "fixture_error"),
        ("print('fixture-private', flush=True)", "invalid_stream"),
        ("print('x' * 70000, flush=True)", "limit_exceeded"),
    ],
)
def test_worker_failures_preserve_only_valid_prefix(support_manifest, monkeypatch, tail, outcome):
    from agentproof.runner import supervisor

    program = (
        'print(\'{"case_id":"return-window","seq":0,"event_type":"case_started","facts":{}}\','
        f" flush=True); {tail}"
    )
    monkeypatch.setattr(supervisor, "_WORKER", (sys.executable, "-I", "-c", program))
    result = supervisor.supervise(support_manifest, timeout_seconds=30)
    assert result.outcome == outcome
    assert result.trace is not None and result.trace.seal is None
    assert len(result.trace.events) == 1
    assert b"fixture-private" not in result.trace.canonical_bytes()


def test_worker_exits_when_its_parent_side_pipe_closes(support_manifest):
    program = (
        "import time; from agentproof.runner import worker; "
        "from agentproof.domain.contracts import TraceEvent; "
        'exec(\'def stall(manifest, emit):\n emit(TraceEvent(case_id="return-window", '
        'seq=0, event_type="case_started", facts={}))\n time.sleep(30)\'); '
        "worker.execute_fixture=stall; raise SystemExit(worker.main())"
    ).replace("\n", "\\n")
    with subprocess.Popen(
        (sys.executable, "-I", "-c", program),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as child:
        assert child.stdin is not None and child.stdout is not None
        try:
            child.stdin.write(support_manifest.canonical_bytes() + b"\n")
            child.stdin.flush()
            # A closed parent write handle generates the same EOF as abrupt parent exit.
            assert b"case_started" in child.stdout.readline()
            child.stdin.close()
            assert child.wait(timeout=3) != 0
        finally:
            if child.poll() is None:
                child.kill()


def test_cancellation_reaps_a_running_worker_and_keeps_the_prefix(support_manifest, monkeypatch):
    from agentproof.domain.trace import TraceRecorder
    from agentproof.runner import supervisor

    program = (
        'print(\'{"case_id":"return-window","seq":0,"event_type":"case_started","facts":{}}\','
        " flush=True); import time; time.sleep(30)"
    )
    monkeypatch.setattr(supervisor, "_WORKER", (sys.executable, "-I", "-c", program))
    recorded = Event()
    requested = Event()
    original = TraceRecorder.accept

    def observe(self, event):
        original(self, event)
        recorded.set()

    monkeypatch.setattr(TraceRecorder, "accept", observe)
    with ThreadPoolExecutor() as pool:
        active = pool.submit(
            supervisor.supervise, support_manifest, timeout_seconds=10, cancel=requested.is_set
        )
        assert recorded.wait(timeout=5)
        requested.set()
        result = active.result(timeout=6)
    assert result.outcome == "cancelled"
    assert result.trace is not None and result.trace.seal is None
    assert len(result.trace.events) == 1


def test_stream_read_failure_after_valid_events_never_yields_a_seal(support_manifest, monkeypatch):
    from agentproof.runner import supervisor

    original = supervisor._read

    def interrupted_read(stream, frames, stop):
        class FailedAtEnd:
            def readline(self, limit):
                raw = stream.readline(limit)
                if not raw:
                    raise OSError("fixture-private")
                return raw

        return original(FailedAtEnd(), frames, stop)

    monkeypatch.setattr(supervisor, "_read", interrupted_read)
    result = supervisor.supervise(support_manifest, timeout_seconds=30)
    assert result.outcome == "invalid_stream"
    assert result.trace is not None and result.trace.seal is None
    assert result.trace.events[-1].event_type == "case_finished"


def test_unverified_cleanup_keeps_volume_owned_after_service_exit(registered, monkeypatch):
    from agentproof.application import service as lifecycle
    from agentproof.persistence import ownership
    from agentproof.runner.supervisor import WorkerCleanupError

    engine, request, manifest = registered
    quarantined = []
    monkeypatch.setattr(ownership, "_QUARANTINED_LOCKS", quarantined)

    def cleanup_unverified(*args, **kwargs):
        raise WorkerCleanupError("synthetic failure to confirm worker termination")

    monkeypatch.setattr(lifecycle, "supervise", cleanup_unverified)
    try:
        with pytest.raises(WorkerCleanupError), lifecycle.LocalRunService(engine) as service:
            service.run(request, manifest)
        with (
            pytest.raises(StorageUnavailable, match="live owner"),
            lifecycle.LocalRunService(engine),
        ):
            pytest.fail("Admission opened despite unverified termination")
    finally:
        for stream in quarantined:
            stream.close()


def test_relative_database_keeps_one_owner_after_working_directory_changes(tmp_path, monkeypatch):
    from agentproof.persistence.ownership import VolumeLock

    monkeypatch.chdir(tmp_path)
    engine = create_sqlite_engine("sqlite:///registry.sqlite3")
    nested = tmp_path / "nested"
    nested.mkdir()
    try:
        with VolumeLock(engine):
            monkeypatch.chdir(nested)
            with pytest.raises(StorageUnavailable, match="live owner"), VolumeLock(engine):
                pytest.fail("Second lock acquired for the same database engine")
    finally:
        engine.dispose()


def test_faulty_arguments_are_explicit(support_manifest):
    from agentproof.runner.supervisor import supervise

    support_manifest.agent.config["profile"] = "faulty"
    faulty = supervise(support_manifest, timeout_seconds=30)
    assert faulty.trace is not None
    assert any(
        event.event_type == "tool_attempt" and event.facts["arguments_valid"] is False
        for event in faulty.trace.events
    )


def test_unexpected_step_timeout_never_yields_a_seal(support_manifest, monkeypatch):
    from agentproof.runner import supervisor

    program = (
        "from agentproof.runner import worker; "
        "from agentproof.runner.adapter import RunContext; "
        "RunContext.step = lambda self: False; "
        "raise SystemExit(worker.main())"
    )
    monkeypatch.setattr(supervisor, "_WORKER", (sys.executable, "-I", "-c", program))
    stopped = supervisor.supervise(support_manifest, timeout_seconds=30)
    assert stopped.outcome == "timed_out"
    assert stopped.trace is not None and stopped.trace.seal is None
    assert stopped.trace.events[-1].facts["termination_reason"] == "step_limit"


def test_concurrent_run_and_volume_owner_leave_existing_reservation_intact(registered, monkeypatch):
    from agentproof.application import service as lifecycle
    from agentproof.persistence.runs import RunnerBusy
    from agentproof.runner.supervisor import FixtureResult

    engine, request, manifest = registered
    running = Event()
    release = Event()

    def hold(*args, **kwargs):
        running.set()
        assert release.wait(timeout=5)
        return FixtureResult(None, "fixture_error")

    monkeypatch.setattr(lifecycle, "supervise", hold)
    with lifecycle.LocalRunService(engine) as service, ThreadPoolExecutor() as pool:
        active = pool.submit(service.run, request, manifest)
        assert running.wait(timeout=5)
        try:
            duplicate = service.run(request, manifest)
            assert duplicate.state == "running"
            with pytest.raises(RunnerBusy):
                service.run(request.model_copy(update={"request_key": uuid4()}), manifest)
            with (
                pytest.raises(StorageUnavailable, match="live owner"),
                lifecycle.LocalRunService(engine),
            ):
                pytest.fail("A second owner recovered the active run")
        finally:
            release.set()
        assert active.result(timeout=5).id == duplicate.id


def test_corrupted_trace_digest_does_not_return_committed_evidence(registered):
    from agentproof.application.service import LocalRunService

    engine, request, manifest = registered
    with LocalRunService(engine) as service:
        run = service.run(request, manifest)
        with engine.begin() as connection:
            connection.execute(text("UPDATE eval_run SET trace_digest = 'incorrect'"))
        with pytest.raises(StorageUnavailable, match="trace failed integrity"):
            service.get(run.id)


def test_trace_insert_failure_rolls_back_events_and_retains_reservation(registered):
    from agentproof.application.service import LocalRunService
    from agentproof.persistence.runs import RunnerBusy

    engine, request, manifest = registered
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TRIGGER fixture_db_failure BEFORE INSERT ON trace_event "
            "WHEN NEW.position = 1 BEGIN SELECT RAISE(ABORT, 'synthetic storage error'); END"
        )
    with LocalRunService(engine) as service, pytest.raises(StorageUnavailable):
        service.run(request, manifest)
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM trace_event")) == 0
        assert connection.scalar(text("SELECT state FROM eval_run")) == "running"
        assert connection.scalar(text("SELECT run_id FROM run_slot")) is not None
    from agentproof.persistence.runs import RunStore

    with pytest.raises(RunnerBusy):
        RunStore(engine).reserve(request.model_copy(update={"request_key": uuid4()}), manifest)


def test_reservation_pins_canonical_types_and_rejects_coercion(registered):
    from agentproof.persistence.runs import RunStore

    engine, request, manifest = registered
    fact = manifest.suite.reference_facts[0]
    registered_suite = manifest.suite.model_copy(
        update={"revision": "boolean", "reference_facts": [fact.model_copy(update={"value": True})]}
    )
    suite_id = RegistryRepository(engine).put_suite(registered_suite).id
    request = request.model_copy(update={"suite_revision_id": suite_id})
    wrong = registered_suite.model_copy(
        update={"reference_facts": [fact.model_copy(update={"value": 1})]}
    )
    with pytest.raises(InvalidInput, match="registered revisions"):
        RunStore(engine).reserve(request, manifest.model_copy(update={"suite": wrong}))
    assert (
        RunStore(engine)
        .reserve(request, manifest.model_copy(update={"suite": registered_suite}))
        .record.state
        == "running"
    )


def test_rolled_back_commit_retries_only_the_matching_reservation(registered):
    from sqlalchemy import event
    from sqlalchemy.exc import OperationalError

    from agentproof.persistence.runs import RunStore

    engine, request, manifest = registered
    store = RunStore(engine)
    reserved = store.reserve(request, manifest)
    assert reserved.token is not None

    def fail_before_commit(_connection):
        raise OperationalError("synthetic commit", {}, RuntimeError("before commit"))

    event.listen(engine, "commit", fail_before_commit, once=True)
    result = store.finish(reserved.record.id, reserved.token, "fixture_error", None)
    assert result.state == "execution_error"
    assert store.finish(reserved.record.id, reserved.token, "fixture_error", None) == result


def test_binary_database_event_is_reported_as_integrity_failure(registered):
    from agentproof.application.service import LocalRunService

    engine, request, manifest = registered
    with LocalRunService(engine) as service:
        run = service.run(request, manifest)
        with engine.begin() as connection:
            connection.execute(text("UPDATE trace_event SET event_json = CAST(event_json AS BLOB)"))
        with pytest.raises(StorageUnavailable, match="trace failed integrity"):
            service.get(run.id)


def test_run_store_requires_sqlite_snapshot_reads(registered):
    from sqlalchemy import create_engine

    from agentproof.persistence.runs import RunStore

    engine, _, _ = registered
    legacy = create_engine(engine.url)
    try:
        with pytest.raises(InvalidInput, match="AgentProof SQLite engine"):
            RunStore(legacy)
    finally:
        legacy.dispose()


def test_startup_interrupt_reaps_worker_and_blocks_new_admissions(registered, monkeypatch):
    from agentproof.application.service import LocalRunService
    from agentproof.runner import supervisor

    engine, request, manifest = registered
    program = "import time; time.sleep(30)"
    monkeypatch.setattr(supervisor, "_WORKER", (sys.executable, "-I", "-c", program))
    processes = []
    popen = supervisor.subprocess.Popen

    def observe(*args, **kwargs):
        process = popen(*args, **kwargs)
        processes.append(process)
        return process

    base_thread = supervisor.Thread
    starts = 0

    class InterruptingThread(base_thread):
        def start(self):
            nonlocal starts
            super().start()
            starts += 1
            if starts == 2:
                raise KeyboardInterrupt

    monkeypatch.setattr(supervisor.subprocess, "Popen", observe)
    monkeypatch.setattr(supervisor, "Thread", InterruptingThread)
    with LocalRunService(engine) as service:
        with pytest.raises(KeyboardInterrupt):
            service.run(request, manifest)
        assert len(processes) == 1 and processes[0].poll() is not None
        with pytest.raises(StorageUnavailable):
            service.run(request, manifest)
    with LocalRunService(engine) as service:
        assert service.run(request, manifest).state == "abandoned"


def test_reported_failure_after_commit_returns_only_the_committed_result(registered, monkeypatch):
    from sqlalchemy.exc import OperationalError

    from agentproof.persistence.runs import RunStore

    engine, request, manifest = registered
    store = RunStore(engine)
    reserved = store.reserve(request, manifest)
    assert reserved.token is not None
    real_finish = store._finish
    calls = []

    def fail_after_commit(*args, **kwargs):
        calls.append(1)
        real_finish(*args, **kwargs)
        raise OperationalError("synthetic driver failure", {}, RuntimeError("after commit"))

    monkeypatch.setattr(store, "_finish", fail_after_commit)
    result = store.finish(reserved.record.id, reserved.token, "fixture_error", None)
    assert result.state == "execution_error" and calls == [1]
