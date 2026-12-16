"""Local supervised execution and durable asynchronous admission."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Condition, Event
from types import TracebackType
from typing import Self
from uuid import UUID

from sqlalchemy import Engine

from agentproof.application.fixture_evaluation import evaluate_execution
from agentproof.domain.contracts import RunManifest, RunRequest
from agentproof.domain.errors import StorageUnavailable
from agentproof.persistence.ownership import VolumeLock
from agentproof.persistence.runs import HistoryPage, RunRecord, RunStore, RunSummary
from agentproof.runner.fixtures import resolve_fixture
from agentproof.runner.supervisor import WorkerCleanupError, check_timeout, supervise


class LocalRunService:
    def __init__(self, engine: Engine) -> None:
        self._store = RunStore(engine)
        self._owner = VolumeLock(engine)
        self._condition = Condition()
        self._closing = Event()
        self._open = False
        self._healthy = False
        self._cleanup_unverified = False
        self._jobs = 0
        self._executor: ThreadPoolExecutor | None = None

    def __enter__(self) -> Self:
        with self._condition:
            if self._cleanup_unverified:
                raise StorageUnavailable("Runner ownership is retained until process exit")
            self._owner.__enter__()
            try:
                self._store.recover_interrupted(self._owner)
                self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="agentproof")
            except BaseException:
                self._owner.__exit__(None, None, None)
                raise
            self._closing.clear()
            self._open = self._healthy = True
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        with self._condition:
            self._open = False
            self._closing.set()
            self._condition.wait_for(lambda: self._jobs == 0)
            if self._executor is not None:
                self._executor.shutdown()
                self._executor = None
            if self._cleanup_unverified:
                self._owner.quarantine()
            else:
                self._owner.__exit__(exc_type, exc, traceback)

    def get(self, run_id: UUID) -> RunRecord:
        return self._store.get(run_id)

    def find_request(self, request: RunRequest) -> RunRecord | None:
        return self._store.find_request(request)

    @property
    def ready(self) -> bool:
        with self._condition:
            return self._open and self._healthy

    def list_runs(
        self, limit: int, before: tuple[datetime, UUID] | None = None
    ) -> list[RunSummary]:
        return self._store.list_runs(limit, before)

    def history[T](
        self,
        limit: int,
        before: tuple[datetime, UUID] | None,
        totals: bool,
        project: Callable[[RunRecord], T],
    ) -> HistoryPage[T]:
        return self._store.history(limit, before, totals, project)

    def submit(self, request: RunRequest, manifest: RunManifest) -> RunRecord:
        """Reserve before dispatch, keeping retries attached to the original run."""
        resolve_fixture(manifest)
        with self._condition:
            if not self._open or not self._healthy or self._executor is None:
                raise StorageUnavailable("Local execution service is unavailable")
            try:
                admission = self._store.reserve(request, manifest)
            except StorageUnavailable:
                self._healthy = False
                raise
            if admission.token is not None:
                self._jobs += 1
                try:
                    self._executor.submit(self._run_background, admission.record, admission.token)
                except RuntimeError:
                    self._jobs -= 1
                    self._healthy = False
                    raise StorageUnavailable("Local execution service could not dispatch") from None
            return admission.record

    def _run_background(self, record: RunRecord, token: UUID) -> None:
        try:
            result = supervise(record.manifest, timeout_seconds=60.0, cancel=self._closing.is_set)
            decision = evaluate_execution(record.manifest, result)
            self._store.finish(record.id, token, result.outcome, result.trace, decision=decision)
        except BaseException as error:
            with self._condition:
                self._healthy = False
                if isinstance(error, WorkerCleanupError):
                    self._cleanup_unverified = True
        finally:
            with self._condition:
                self._jobs -= 1
                self._condition.notify_all()

    def run(
        self,
        request: RunRequest,
        manifest: RunManifest,
        *,
        timeout_seconds: float = 60.0,
        cancel: Event | None = None,
    ) -> RunRecord:
        check_timeout(timeout_seconds)
        resolve_fixture(manifest)
        with self._condition:
            if not self._open or not self._healthy:
                raise StorageUnavailable("Local execution service is unavailable")
            self._jobs += 1
        owns_run = False
        try:
            admission = self._store.reserve(request, manifest)
            if admission.token is None:
                return admission.record
            owns_run = True
            result = supervise(
                admission.record.manifest,
                timeout_seconds=timeout_seconds,
                cancel=lambda: self._closing.is_set() or (cancel is not None and cancel.is_set()),
            )
            return self._store.finish(
                admission.record.id, admission.token, result.outcome, result.trace
            )
        except BaseException as error:
            if (
                owns_run
                or isinstance(error, StorageUnavailable)
                or not isinstance(error, Exception)
            ):
                with self._condition:
                    self._healthy = False
                    if isinstance(error, WorkerCleanupError):
                        self._cleanup_unverified = True
            raise
        finally:
            with self._condition:
                self._jobs -= 1
                self._condition.notify_all()
