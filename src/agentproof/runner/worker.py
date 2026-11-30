"""Child entry point with a single bounded, versioned JSON input."""

import os
import sys
from threading import Thread

from agentproof.domain.contracts import MANIFEST_BYTES, RunManifest, TraceEvent
from agentproof.runner.fixtures import execute_fixture


def _emit(event: TraceEvent) -> None:
    sys.stdout.buffer.write(event.canonical_bytes() + b"\n")
    sys.stdout.buffer.flush()


def _watch_parent() -> None:
    # No control bytes follow the manifest. A closed or broken pipe means the owner is gone.
    try:
        os.read(sys.stdin.fileno(), 1)
    finally:
        os._exit(1)


def main() -> int:
    try:
        raw = sys.stdin.buffer.readline(MANIFEST_BYTES + 2)
        if not raw.endswith(b"\n") or len(raw) > MANIFEST_BYTES + 1:
            return 1
        Thread(target=_watch_parent, daemon=True).start()
        manifest = RunManifest.from_json(raw[:-1])
        execute_fixture(manifest, _emit)
    except Exception:
        # The child protocol has no diagnostic text channel.
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
