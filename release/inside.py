"""Pipe this file to python inside a disposable running release container."""

import importlib.util
import os
import sqlite3
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path


def status(path: str, method: str = "GET") -> int:
    with closing(HTTPConnection("127.0.0.1", 8000, timeout=5)) as client:
        client.request(method, path)
        return client.getresponse().status


assert os.getuid() == os.getgid() == 10001
assert not os.access("/srv", os.W_OK)
assert not Path("/var/run/docker.sock").exists()
modules = Path("/srv/web/node_modules")
assert (modules / "next").is_dir()
assert not (modules / "sharp").exists() and not (modules / "@img").exists()
assert not any(key in os.environ for key in ("AGENTPROOF_API_TOKEN", "AGENTPROOF_DATABASE_URL"))
for table in ("tcp", "tcp6"):
    for row in Path("/proc/net", table).read_text().splitlines()[1:]:
        address, state = row.split()[1:4:2]
        if state == "0A" and address.endswith(":1F40"):
            assert address == "0100007F:1F40"
assert status("/healthz") == status("/readyz") == 200

if os.environ["AGENTPROOF_MODE"] == "demo":
    from release.demo_api import connect

    assert importlib.util.find_spec("agentproof") is None
    assert status("/v1/dashboard/fixtures") == status("/openapi.json") == 404
    for path in ("/v1/runs", "/v1/reports/inspect", "/v1/reports/replay", "/v1/agents"):
        for verb in ("POST", "PUT", "PATCH", "DELETE"):
            assert status(path, verb) == 405
    snapshot = Path("/srv/demo.db")
    assert not os.access(snapshot, os.W_OK)
    with closing(connect(snapshot)) as conn:
        assert conn.execute("SELECT count(*) FROM responses").fetchone() == (8,)
        conn.execute("PRAGMA query_only=OFF")
        try:
            conn.execute("CREATE TABLE write_probe(id INTEGER)")
        except sqlite3.OperationalError as error:
            assert error.sqlite_errorcode == sqlite3.SQLITE_READONLY
        else:
            raise AssertionError("Writable public snapshot")
else:
    assert status("/v1/runs") == 401
    assert os.access("/data/agentproof.sqlite3", os.W_OK)
    with closing(sqlite3.connect("file:/data/agentproof.sqlite3?mode=ro", uri=True)) as conn:
        assert conn.execute("SELECT version_num FROM alembic_version").fetchone()
        assert conn.execute("PRAGMA integrity_check").fetchone() == ("ok",)
print("Container privileges, bindings, health, access and storage verified")
