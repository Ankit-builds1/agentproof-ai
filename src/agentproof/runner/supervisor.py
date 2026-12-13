"""Run fixed trusted fixture code with a parent-owned deadline and bounded stream."""

import math
import os
import subprocess
import sys
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from enum import Enum
from queue import Empty, Full, Queue
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic
from typing import BinaryIO

from agentproof.domain.contracts import RecordedTrace, RunManifest, TraceEvent
from agentproof.domain.errors import InvalidInput, StorageUnavailable
from agentproof.domain.trace import ExecutionOutcome, TraceLimitExceeded, TraceRecorder
from agentproof.runner.fixtures import resolve_fixture

_WORKER = (sys.executable, "-I", "-B", "-m", "agentproof.runner.worker")
_MAX_FRAME = 64 * 1024
_POLL = 0.025
_MAX_WALL_SECONDS = 60.0


@dataclass(frozen=True, slots=True)
class FixtureResult:
    trace: RecordedTrace | None
    outcome: ExecutionOutcome


class WorkerCleanupError(StorageUnavailable):
    """Termination or I/O cleanup could not be confirmed."""


class _ReadSignal(Enum):
    EOF = 1
    FAILED = 2


type _Frame = bytes | _ReadSignal


def check_timeout(timeout_seconds: float) -> None:
    if not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= _MAX_WALL_SECONDS:
        raise InvalidInput("Fixture deadline must be positive and at most 60 seconds")


def _read(stream: BinaryIO, frames: Queue[_Frame], stop: Event) -> None:
    while not stop.is_set():
        try:
            frame: _Frame = stream.readline(_MAX_FRAME + 1) or _ReadSignal.EOF
        except OSError:
            frame = _ReadSignal.FAILED
        while not stop.is_set():
            try:
                frames.put(frame, timeout=_POLL)
            except Full:
                continue
            break
        if isinstance(frame, _ReadSignal) or len(frame) > _MAX_FRAME or not frame.endswith(b"\n"):
            return


def _write_manifest(stream: BinaryIO, data: bytes) -> None:
    try:
        stream.write(data + b"\n")
        stream.flush()
    except OSError:
        # The consumer determines the outcome from the child exit and frame stream.
        pass


def _consume(
    process: subprocess.Popen[bytes],
    frames: Queue[_Frame],
    recorder: TraceRecorder,
    deadline: float,
    cancel: Callable[[], bool] | None,
) -> ExecutionOutcome:
    eof = False
    while True:
        if cancel is not None and cancel():
            return "cancelled"
        remaining = deadline - monotonic()
        if remaining <= 0:
            return "timed_out"
        if eof:
            try:
                code = process.wait(timeout=min(remaining, _POLL))
                return "completed" if code == 0 else "fixture_error"
            except subprocess.TimeoutExpired:
                continue
        try:
            raw = frames.get(timeout=min(remaining, _POLL))
        except Empty:
            continue
        if raw is _ReadSignal.FAILED:
            return "invalid_stream"
        if raw is _ReadSignal.EOF:
            eof = True
            continue
        if len(raw) > _MAX_FRAME:
            return "limit_exceeded"
        if not raw.endswith(b"\n"):
            return "invalid_stream"
        try:
            event = TraceEvent.from_json(raw)
            if event.facts.get("termination_reason") == "wall_timeout":
                return "invalid_stream"
            recorder.accept(event)
        except TraceLimitExceeded:
            return "limit_exceeded"
        except InvalidInput:
            return "invalid_stream"


def _stop_worker(process: subprocess.Popen[bytes], stop: Event, threads: list[Thread]) -> None:
    stop.set()
    try:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        raise WorkerCleanupError("Fixture subprocess cleanup could not be verified") from None
    for thread in threads:
        if thread.ident is not None:
            thread.join(timeout=3)
    if any(thread.is_alive() for thread in threads):
        raise WorkerCleanupError("Fixture stream cleanup could not be verified")
    for stream in (process.stdin, process.stdout):
        if stream is not None:
            # A killed child may have closed its pipe during the final input flush.
            with suppress(OSError):
                stream.close()


def supervise(
    manifest: RunManifest,
    *,
    timeout_seconds: float = _MAX_WALL_SECONDS,
    cancel: Callable[[], bool] | None = None,
) -> FixtureResult:
    check_timeout(timeout_seconds)
    resolve_fixture(manifest)
    deadline = monotonic() + timeout_seconds
    if cancel is not None and cancel():
        return FixtureResult(None, "cancelled")
    raw_manifest = manifest.canonical_bytes()
    manifest = RunManifest.from_json(raw_manifest)
    recorder = TraceRecorder(manifest)
    environment = {key: os.environ[key] for key in ("SystemRoot",) if key in os.environ}
    with TemporaryDirectory(ignore_cleanup_errors=True) as workdir:
        process: subprocess.Popen[bytes] | None = None
        stop = Event()
        threads: list[Thread] = []
        try:
            try:
                process = subprocess.Popen(
                    _WORKER,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    cwd=workdir,
                    env=environment,
                )
            except OSError:
                return FixtureResult(None, "fixture_error")
            stream = process.stdout
            control = process.stdin
            assert stream is not None and control is not None
            frames: Queue[_Frame] = Queue(maxsize=16)
            threads.extend(
                (
                    Thread(target=_read, args=(stream, frames, stop), daemon=True),
                    Thread(target=_write_manifest, args=(control, raw_manifest), daemon=True),
                )
            )
            try:
                for thread in threads:
                    thread.start()
            except RuntimeError:
                return FixtureResult(None, "fixture_error")
            outcome = _consume(process, frames, recorder, deadline, cancel)
        finally:
            if process is not None:
                try:
                    _stop_worker(process, stop, threads)
                except (KeyboardInterrupt, SystemExit):
                    raise WorkerCleanupError("Fixture cleanup was interrupted") from None
    if outcome == "completed":
        if recorder.unexpected_timeout:
            outcome = "timed_out"
        else:
            try:
                return FixtureResult(recorder.snapshot(sealed=True), outcome)
            except InvalidInput:
                outcome = "invalid_stream"
    partial = recorder.snapshot(sealed=False)
    return FixtureResult(partial if partial.events else None, outcome)
