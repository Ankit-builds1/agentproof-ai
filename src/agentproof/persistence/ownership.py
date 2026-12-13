"""Same-host exclusive ownership for local execution recovery."""

import sys
from pathlib import Path
from types import TracebackType
from typing import BinaryIO, Self

from sqlalchemy import Engine

from agentproof.domain.errors import InvalidInput, StorageUnavailable

_QUARANTINED_LOCKS: list[BinaryIO] = []


def _lock_path(engine: Engine) -> Path:
    database = engine.url.database
    if engine.dialect.name != "sqlite" or not database or not Path(database).is_absolute():
        raise InvalidInput("The local runner requires a pinned SQLite file path")
    return Path(database).parent / ".agentproof-runner.lock"


class VolumeLock:
    def __init__(self, engine: Engine) -> None:
        self._path = _lock_path(engine)
        self._file: BinaryIO | None = None

    def __enter__(self) -> Self:
        if self._file is not None:
            raise StorageUnavailable("Runner volume already has a live owner")
        try:
            stream = self._path.open("a+b")
        except OSError:
            raise StorageUnavailable("Runner volume lock could not be opened") from None
        try:
            stream.seek(0)
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            stream.close()
            raise StorageUnavailable("Runner volume already has a live owner") from None
        self._file = stream
        return self

    def holds(self, engine: Engine) -> bool:
        return self._file is not None and self._path == _lock_path(engine)

    def quarantine(self) -> None:
        """Keep ownership until host-process exit when cleanup cannot be proven."""
        if self._file is not None:
            _QUARANTINED_LOCKS.append(self._file)
            self._file = None

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._file is not None:
            stream, self._file = self._file, None
            stream.close()
