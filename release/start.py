"""Linux container entry point. The image, not runtime configuration, selects the product."""

import fcntl
import http.client
import os
import re
import secrets
import signal
import subprocess
import sys
import time
from contextlib import ExitStack
from types import FrameType

# Render waits up to 15 minutes. A free instance has a tenth of a CPU, so allow a slow first start.
START_SECONDS = 180
stopping = False


def stop(_signum: int, _frame: FrameType | None) -> None:
    global stopping
    stopping = True


def paused(seconds: float) -> bool:
    if not stopping:
        time.sleep(seconds)
    return stopping


def dashboard_port(mode: str) -> int:
    raw = os.getenv("PORT", "10000" if mode == "demo" else "3000")
    if not re.fullmatch(r"[1-9][0-9]{3,4}", raw):
        raise ValueError
    port = int(raw)
    if not 1024 <= port <= 65535 or port in (8000, 18012, 18013, 19099):
        raise ValueError
    if mode == "local" and port != 3000:
        raise ValueError
    return port


def healthy(port: int, path: str) -> bool:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=4)
    try:
        conn.request("GET", path)
        return conn.getresponse().status == 200
    except (OSError, http.client.HTTPException):
        return False
    finally:
        conn.close()


def shutdown(child: subprocess.Popen[bytes]) -> None:
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


def supervise(mode: str) -> int:
    if mode not in {"local", "demo"} or os.getenv("AGENTPROOF_MODE") != mode:
        raise ValueError
    # Render sets RENDER=true. Never expose a local image or guess a managed host.
    if "RENDER" in os.environ and (
        os.environ["RENDER"] != "true"
        or mode != "demo"
        or "PORT" not in os.environ
        or "RENDER_EXTERNAL_HOSTNAME" not in os.environ
    ):
        raise ValueError
    if "RENDER_EXTERNAL_HOSTNAME" in os.environ and (
        mode != "demo"
        or not re.fullmatch(
            r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.onrender\.com",
            os.environ["RENDER_EXTERNAL_HOSTNAME"],
        )
    ):
        raise ValueError
    port = dashboard_port(mode)
    # Never inherit provider credentials, proxy settings or client-supplied database paths.
    env = {k: os.environ[k] for k in ("PATH", "PYTHONDONTWRITEBYTECODE", "PYTHONUNBUFFERED")}
    env["AGENTPROOF_MODE"] = mode
    api = "release.demo_api"
    python = [sys.executable, "-m"]
    with ExitStack() as stack:
        if mode == "local":
            lock = stack.enter_context(open("/data/.instance.lock", "a"))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            env["AGENTPROOF_DATABASE_URL"] = "sqlite:////data/agentproof.sqlite3"
            migration = subprocess.Popen([*python, "alembic", "upgrade", "head"], env=env)
            stack.callback(shutdown, migration)
            deadline = time.monotonic() + 60
            while migration.poll() is None:
                if paused(0.1):
                    return 0
                if time.monotonic() > deadline:
                    raise TimeoutError
            if migration.returncode:
                raise RuntimeError
            api = "agentproof.api.main"
            env["AGENTPROOF_API_TOKEN"] = secrets.token_urlsafe(36)
        elif any(
            k in os.environ
            for k in ("AGENTPROOF_API_TOKEN", "AGENTPROOF_DATABASE_URL", "AGENTPROOF_BASE_URL")
        ):
            raise ValueError

        backend = subprocess.Popen([*python, api], env=env)
        stack.callback(shutdown, backend)
        deadline = time.monotonic() + START_SECONDS
        while not healthy(8000, "/readyz"):
            if paused(0.2):
                return 0
            if backend.poll() is not None or time.monotonic() > deadline:
                raise RuntimeError

        env.pop("AGENTPROOF_DATABASE_URL", None)
        if mode == "demo" and "RENDER_EXTERNAL_HOSTNAME" in os.environ:
            env["RENDER_EXTERNAL_HOSTNAME"] = os.environ["RENDER_EXTERNAL_HOSTNAME"]
        env.update(
            HOSTNAME="0.0.0.0", PORT=str(port), NODE_ENV="production", NEXT_TELEMETRY_DISABLED="1"
        )
        web = subprocess.Popen(["node", "server.js"], env=env, cwd="/srv/web")
        stack.callback(shutdown, web)
        while not paused(0.2):
            if backend.poll() is not None or web.poll() is not None:
                raise RuntimeError
    return 0


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    os.umask(0o077)
    try:
        if sys.argv[1:] == ["check"]:
            port = dashboard_port(os.environ["AGENTPROOF_MODE"])
            sys.exit(0 if healthy(port, "/api/connection") else 1)
        if len(sys.argv) != 2:
            raise ValueError
        sys.exit(supervise(sys.argv[1]))
    except (KeyError, OSError, ValueError, RuntimeError):
        sys.exit("Invalid container settings or service failure. Check mode, port and storage.")
