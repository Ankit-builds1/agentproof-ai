"""Check a hosted or staged demo over HTTPS with synthetic, read-only requests. Changes nothing."""

import argparse
import json
import re
import socket
import ssl
import sys
import time
from http.client import HTTPConnection
from pathlib import Path

from ci.controls import EXPECTED

NOTICES = Path(__file__).resolve().parents[1] / "frontend/public/third-party-notices.txt"
PRIVATE = re.compile(
    rb"(?i)bearer [a-z0-9_-]{20}|AGENTPROOF_(API_TOKEN|DATABASE_URL)|[a-z]:[\\/]+users"
    rb"|/home/[a-z]+/|Traceback \(most|gh[pousr]_[a-z0-9]{20}|-----BEGIN [A-Z ]*PRIVATE"
)
PAGES = ("/runs", "/trace", "/findings", "/compare", "/reports", "/connection", "/licences")
WRITES = ("POST", "PUT", "PATCH", "DELETE")
Reply = tuple[int, bytes]


class Site:
    """One HTTPS origin. The connect address lets staging answer for the hosted name."""

    def __init__(self, host: str, connect: str, ca: str | None) -> None:
        self.host = host
        address, _, port = connect.partition(":")
        self.address = (address, int(port or 443))
        self.tls = ssl.create_default_context(cafile=ca)

    def call(self, path: str, method: str = "GET", action: str = "", origin: str = "") -> Reply:
        headers = {"Host": self.host, "Origin": origin or f"https://{self.host}"}
        if action:
            headers |= {"X-AgentProof-Action": action, "Content-Type": "application/json"}
        raw = socket.create_connection(self.address, 60)
        with self.tls.wrap_socket(raw, server_hostname=self.host) as stream:
            conn = HTTPConnection(self.host)
            conn.sock = stream
            conn.request(method, path, body=b"{}" if action else None, headers=headers)
            reply = conn.getresponse()
            return reply.status, reply.read()

    def read(self, path: str) -> bytes:
        status, body = self.call(path)
        if status != 200:
            raise ValueError(f"{path} returned {status}")
        return body


def history(site: Site) -> dict[str, str]:
    page = json.loads(site.read("/api/runs"))
    found = {}
    for run in page["items"]:
        evidence = json.loads(site.read(f"/api/runs/{run['id']}/evidence"))
        if not evidence["sealed"]:
            raise ValueError("Unsealed run")
        found[run["id"]] = evidence["decision_digest"]
    return found


def accept(site: Site, wait: int) -> dict[str, object]:
    start = time.monotonic()
    while True:
        try:
            if json.loads(site.read("/api/connection")) == {"status": "connected", "hasRuns": True}:
                break
        except ssl.SSLCertVerificationError:
            raise
        except (OSError, ValueError):
            pass
        if time.monotonic() - start > wait:
            raise TimeoutError("The demo did not become ready")
        time.sleep(1)
    first = time.monotonic() - start
    times = []
    for _ in range(10):
        begin = time.monotonic()
        site.read("/api/connection")
        times.append(time.monotonic() - begin)

    before = history(site)
    page = site.read("/")
    assets = sorted(set(re.findall(rb'(?:src|href)="(/[^"#?]+\.(?:js|css|svg|woff2))', page)))
    bodies = [page, *(site.read(a.decode()) for a in assets)]
    bodies += [site.read(path) for path in (*PAGES, "/api/runs", "/api/sample")]
    run = next(iter(before), "missing")
    denied = [
        site.call("/api/runs", "POST", "submit")[0],
        site.call("/api/reports/inspect", "POST", "inspect")[0],
        site.call("/api/reports/replay", "POST", "replay")[0],
        *(site.call("/api/runs", verb)[0] for verb in WRITES),
    ]
    hidden = [site.call(path) for path in ("/readyz", "/healthz", "/openapi.json", "/v1/runs")]
    pinned = {control["digest"] for control in EXPECTED.values()}
    sample = json.loads(site.read("/api/sample"))
    return {
        "certificate": True,
        "read_only_page": b"Read-only demo" in page,
        "notices": site.read("/third-party-notices.txt") == NOTICES.read_bytes(),
        "synthetic_history": len(before) == 2 and set(before.values()) == pinned,
        "sample": sample["decision_digest"] == EXPECTED["faulty"]["digest"],
        "writes_denied": set(denied) == {405},
        "report_denied": site.call(f"/api/runs/{run}/report")[0] == 403,
        "foreign_origin_denied": site.call("/api/connection", origin="https://foreign.invalid")[0]
        == 403,
        "backend_hidden": all(status == 404 for status, _ in hidden),
        "no_private_data": len(assets) > 3 and not any(PRIVATE.search(body) for body in bodies),
        "history_unchanged": history(site) == before,
        "warm_probe_under_5s": max(times) < 5,
        "seconds_to_ready": round(first, 1),
        "slowest_warm_probe": round(max(times), 2),
        "assets_checked": len(assets),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", help="Assigned host name, for example agentproof-demo.onrender.com")
    parser.add_argument("--connect", help="Staging address as host:port. Defaults to the host")
    parser.add_argument("--ca", help="Certificate file for a staging proxy")
    parser.add_argument("--wait", type=int, default=300, help="Seconds allowed for a cold start")
    args = parser.parse_args()
    results = accept(Site(args.host, args.connect or args.host, args.ca), args.wait)
    print(json.dumps(results, indent=1))
    return int(any(value is False for value in results.values()))


if __name__ == "__main__":
    sys.exit(main())
