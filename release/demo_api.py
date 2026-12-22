"""Serve a fixed map of public synthetic responses without the owner application."""

import hashlib
import os
import sqlite3
from contextlib import closing
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request, Response


def connect(snapshot: Path) -> sqlite3.Connection:
    db = sqlite3.connect(snapshot.as_uri() + "?mode=ro&immutable=1", uri=True)
    db.execute("PRAGMA query_only=ON")
    db.execute("PRAGMA trusted_schema=OFF")
    return db


def create_app(directory: Path) -> FastAPI:
    if os.environ.get("AGENTPROOF_MODE") != "demo":
        raise ValueError("Expected demo mode")
    snapshot = directory / "demo.db"
    digest = (directory / "demo.sha256").read_text(encoding="ascii")
    if hashlib.sha256(snapshot.read_bytes()).hexdigest() != digest:
        raise ValueError("Snapshot integrity check failed")
    with closing(connect(snapshot)) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("Invalid SQLite snapshot")

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)

    @app.get("/{path:path}")
    def read(request: Request) -> Response:
        headers = request.headers
        if headers.getlist("host") != ["127.0.0.1:8000"]:
            return Response(status_code=400)
        if "transfer-encoding" in headers or headers.getlist("content-length") not in ([], ["0"]):
            return Response(status_code=400)
        raw: bytes = request.scope["raw_path"]
        query: bytes = request.scope["query_string"]
        if len(raw) + len(query) > 128 or not raw.isascii() or not query.isascii():
            return Response(status_code=400)
        key = raw.decode("ascii") + ("?" + query.decode("ascii") if query else "")
        if key == "/healthz":
            return Response('{"status":"ok"}', media_type="application/json")
        ready = key == "/readyz"
        try:
            with closing(connect(snapshot)) as db:
                row = db.execute(
                    "SELECT body FROM responses WHERE path = ?",
                    ("/v1/demo/sample" if ready else key,),
                ).fetchone()
        except sqlite3.Error:
            return Response(status_code=503)
        if row is None:
            return Response(status_code=503 if ready else 404)
        return Response(
            b'{"status":"ready"}' if ready else row[0],
            media_type="application/json",
            headers={"Cache-Control": "no-store"},
        )

    return app


if __name__ == "__main__":
    uvicorn.run(
        create_app(Path.cwd()),
        host="127.0.0.1",
        port=8000,
        proxy_headers=False,
        access_log=False,
        ws="none",
    )
