"""The hosted checks must fail closed when a demo exposes writes, data or altered results."""

import json
import shutil
import ssl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

from ci.controls import EXPECTED
from ci.edge import edge
from release.acceptance import NOTICES, PAGES, Site, accept

HOST = "agentproof-demo.onrender.com"
FAILURES = {
    "": set(),
    "write": {"writes_denied"},
    "backend": {"backend_hidden"},
    "digest": {"synthetic_history", "sample"},
    "leak": {"no_private_data"},
    "page": {"no_private_data"},
    "origin": {"foreign_origin_denied"},
}


def handler(fault: str) -> type[BaseHTTPRequestHandler]:
    digests = {name: control["digest"] for name, control in EXPECTED.items()}
    if fault == "digest":
        digests = dict.fromkeys(digests, "sha256:" + "0" * 64)
    names = [f"/static/{n}.js" for n in range(5)]
    page = "Read-only demo" + "".join(f'<script src="{n}"></script>' for n in names)
    data: dict[str, object] = {
        "/api/connection": {"status": "connected", "hasRuns": True},
        "/api/runs": {"items": [{"id": name} for name in digests]},
        "/api/sample": {"decision_digest": digests["faulty"]},
        **{
            f"/api/runs/{n}/evidence": {"sealed": True, "decision_digest": d}
            for n, d in digests.items()
        },
    }
    pages = {
        "/": page,
        **dict.fromkeys(PAGES, page),
        **dict.fromkeys(names, ""),
    }
    if fault == "leak":
        pages[names[2]] = 'fetch("C:/Users/someone/trace")'

    if fault == "page":
        pages["/findings"] = "Traceback (most recent call last)"

    class Demo(BaseHTTPRequestHandler):
        def answer(self) -> None:
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            status, body = 404, b""
            if self.command != "GET":
                status = 200 if fault == "write" else 405
            elif (
                "foreign" in self.headers.get("Origin", "")
                and fault != "origin"
                or self.path.endswith("/report")
            ):
                status = 403
            elif self.path in data:
                status, body = 200, json.dumps(data[self.path]).encode()
            elif self.path in pages:
                status, body = 200, pages[self.path].encode()
            elif self.path == "/third-party-notices.txt":
                status, body = 200, NOTICES.read_bytes()
            elif self.path == "/openapi.json" and fault == "backend":
                status = 200
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = answer

        def log_message(self, *args: object) -> None:
            pass

    return Demo


@pytest.mark.skipif(shutil.which("openssl") is None, reason="Needs openssl for a test certificate")
@pytest.mark.parametrize("fault", FAILURES)
def test_acceptance_reports_only_the_real_fault(fault: str) -> None:
    with ThreadingHTTPServer(("127.0.0.1", 0), handler(fault)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with edge(HOST, server.server_port) as (address, trusted):
            results = accept(Site(HOST, address, trusted), 20)
            with pytest.raises(ssl.SSLCertVerificationError):
                accept(Site(HOST, address, None), 5)
        server.shutdown()
    assert {name for name, value in results.items() if value is False} == FAILURES[fault]
