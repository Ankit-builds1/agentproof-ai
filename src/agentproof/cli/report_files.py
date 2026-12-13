"""Bounded access to explicitly selected local report files."""

import os
import stat
from contextlib import suppress
from pathlib import Path
from tempfile import NamedTemporaryFile

from agentproof.domain.canonical import MAX_REPORT_BYTES
from agentproof.domain.errors import InvalidInput

REPORT_SUFFIX = ".agentproof.json"


class LocalFileError(InvalidInput):
    """A local path or filesystem operation failed with a safe diagnostic."""


def validate_local_path(path: Path) -> Path:
    """Resolve a local path without following symlinks or reparse points."""
    if ".." in path.parts or (path.anchor and not path.is_absolute()):
        raise LocalFileError("Choose a local path without parent traversal.")
    local = path.absolute()
    if str(local).startswith(("//", "\\")) or str(path).startswith(("//", "\\")):
        raise LocalFileError(
            "Choose a local path. Network shares and device paths are unsupported."
        )
    if os.name == "nt" and any(
        ":" in part or part.endswith((".", " ")) or Path(part).is_reserved()
        for part in local.parts[1:]
    ):
        raise LocalFileError("Choose a local path without Windows device names or stream syntax.")
    try:
        for component in (*reversed(local.parents), local):
            try:
                attributes = component.lstat()
            except FileNotFoundError:
                continue
            if stat.S_ISLNK(attributes.st_mode) or (
                getattr(attributes, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            ):
                raise LocalFileError("Choose a local path without links or reparse points.")
    except LocalFileError:
        raise
    except (OSError, ValueError):
        raise LocalFileError("Local path could not be accessed.") from None
    return local


def read_local_file(path: Path, *, max_bytes: int) -> bytes:
    local = validate_local_path(path)
    try:
        if not stat.S_ISREG(local.lstat().st_mode):
            raise LocalFileError("Input must be a local regular file.")
        flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
        with os.fdopen(os.open(local, flags | getattr(os, "O_BINARY", 0)), "rb") as source:
            attributes = os.fstat(source.fileno())
            if not stat.S_ISREG(attributes.st_mode):
                raise LocalFileError("Input must be a local regular file.")
            if attributes.st_size > max_bytes:
                raise LocalFileError("Input exceeds the file size limit.")
            data = source.read(max_bytes + 1)
    except LocalFileError:
        raise
    except (OSError, ValueError):
        raise LocalFileError("Local input file could not be read.") from None
    if len(data) > max_bytes:
        raise LocalFileError("Input exceeds the file size limit.")
    return data


def _require_report_suffix(path: Path) -> None:
    if not path.name.endswith(REPORT_SUFFIX):
        raise LocalFileError("Choose a local file ending in .agentproof.json.")


def read_report_file(path: Path) -> bytes:
    _require_report_suffix(path)
    return read_local_file(path, max_bytes=MAX_REPORT_BYTES)


def write_report_file(path: Path, raw: bytes) -> None:
    _require_report_suffix(path)
    local = validate_local_path(path)
    if len(raw) > MAX_REPORT_BYTES:
        raise LocalFileError("Report exceeds the file size limit.")
    temporary: Path | None = None
    try:
        # An atomic link publishes the complete sibling file without replacing a destination.
        with NamedTemporaryFile(dir=local.parent, prefix=".agentproof-", delete=False) as output:
            temporary = Path(output.name)
            output.write(raw)
            output.flush()
            os.fsync(output.fileno())
        os.link(temporary, local)
    except FileExistsError:
        raise LocalFileError("The report destination already exists. Choose a new file.") from None
    except (OSError, ValueError):
        raise LocalFileError("Report could not be written to the local destination.") from None
    finally:
        if temporary is not None:
            # Cleanup cannot change a completed write or hide its original error.
            with suppress(OSError):
                temporary.unlink()
