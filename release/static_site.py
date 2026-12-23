"""Build, check and probe the public demo as plain files. Never starts an agent."""

import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import time
from collections import Counter
from contextlib import closing, suppress
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, urlsplit

import yaml

from agentproof.domain.canonical import bytes_digest, canonical_bytes
from ci.controls import EXPECTED

Reply = tuple[int, dict[str, str], bytes]
ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
RECORDED = FRONTEND / "recorded"
STATIC = ROOT / "release/static"
MANIFEST = STATIC / "SHA256SUMS"
NOTICES = FRONTEND / "public/third-party-notices.txt"
WORK = Path("/tmp/agentproof-static-build")
SOURCES = (
    "app",
    "components",
    "lib",
    "node_modules",
    "package-lock.json",
    "package.json",
    "postcss.config.mjs",
    "next.config.ts",
    "public",
    "recorded",
    "tsconfig.json",
)
TYPES = {".html", ".js", ".css", ".woff2", ".svg", ".txt", ".json"}
PAGES = (
    "/",
    "/runs/",
    "/trace/",
    "/findings/",
    "/compare/",
    "/reports/",
    "/connection/",
    "/licences/",
)
WRITES = ("POST", "PUT", "PATCH", "DELETE")
# The notice file quotes file locations from upstream licences and the container, so it is compared
# with the reviewed copy instead.
PRIVATE = re.compile(
    rb"(?i)bearer [a-z0-9_-]{20}|agentproof_[a-z]+|/(?:home|root|users|srv|tmp|mnt|workspace)/"
    rb"|\b[a-z]:[\\/]+(?:users|projects|windows|program|temp|agentproof)|\.artifacts"
    rb"|traceback \(most|sourcemappingurl|gh[pousr]_[a-z0-9]{20}|github_pat_"
    rb"|\bakia[0-9a-z]{16}|\beyj[a-z0-9_-]{20,}\.|-----begin [a-z ]*private"
    rb"|[a-z0-9._%+-]+@[a-z0-9-]+\.(?:com|in|org|net)\b"
)


def require(condition: object, message: str) -> None:
    if not condition:
        raise ValueError(message)


def record(database: Path) -> None:
    """Keep one reviewed synthetic snapshot in Git, so that every build uses the same run IDs."""
    require(not RECORDED.exists(), "A recording exists. Remove it on purpose before replacing it")
    with closing(sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)) as db:
        rows = dict(db.execute("SELECT path, body FROM responses"))
    files = {"runs": rows["/v1/dashboard/runs?limit=5"], "sample": rows["/v1/demo/sample"]}
    for path, body in rows.items():
        if match := re.fullmatch(r"/v1/dashboard/runs/([0-9a-f-]{36})(/evidence)?", path):
            files[("evidence-" if match[2] else "run-") + match[1]] = body
    RECORDED.mkdir()
    for name, body in files.items():
        (RECORDED / f"{name}.json").write_bytes(body)
    recorded(RECORDED)


def recorded(folder: Path) -> set[str]:
    """Accept only the two pinned synthetic runs and the report made from one of them."""
    runs = json.loads((folder / "runs.json").read_bytes())
    require(runs["total"] == len(runs["items"]) == 2, "Expected two recorded runs")
    names = {"runs.json", "sample.json"}
    digests = set()
    for run in runs["items"]:
        names |= {f"run-{run['id']}.json", f"evidence-{run['id']}.json"}
        require(json.loads((folder / f"run-{run['id']}.json").read_bytes()) == run, "Run differs")
        evidence = json.loads((folder / f"evidence-{run['id']}.json").read_bytes())
        digest = bytes_digest(canonical_bytes(evidence["decision"]))
        require(evidence["run"] == run and evidence["sealed"], "Evidence belongs to another run")
        require(evidence["decision_digest"] == digest, "Decision digest mismatch")
        require(not evidence["exportable"], "Export must stay off")
        digests.add(digest)
    require(digests == {item["digest"] for item in EXPECTED.values()}, "Unexpected decisions")
    sample = json.loads((folder / "sample.json").read_bytes())
    require(sample["decision_digest"] == EXPECTED["faulty"]["digest"], "Unexpected sample")
    require({path.name for path in folder.iterdir()} == names, "Unexpected recorded file")
    return names


def build(target: Path, frontend: Path = FRONTEND) -> None:
    """Build a clean copy in one fixed folder. Next.js derives chunk names from the full path."""
    require(os.name == "posix", "Build on Linux, or let the GitHub check do it")
    require(not target.exists(), "The output folder already exists")
    npm = shutil.which("npm")
    require(npm, "npm is missing")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("AGENTPROOF_", "NEXT_"))}
    env |= {"AGENTPROOF_MODE": "static", "NEXT_TELEMETRY_DISABLED": "1", "NODE_ENV": "production"}
    WORK.mkdir(mode=0o700)
    try:
        for name in SOURCES:
            source = frontend / name
            if source.is_dir():
                shutil.copytree(source, WORK / name, symlinks=True)
            else:
                shutil.copyfile(source, WORK / name)
        subprocess.run([str(npm), "run", "build"], cwd=WORK, env=env, check=True)
        shutil.copytree(WORK / "out", target)
        shutil.copytree(WORK / "recorded", target / "data")
    finally:
        shutil.rmtree(WORK)


def hashes(site: Path) -> dict[str, str]:
    return {
        path.relative_to(site).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(site.rglob("*"))
        if not path.is_dir()
    }


def manifest() -> dict[str, str]:
    lines = MANIFEST.read_text(encoding="utf-8").splitlines()
    return {name: digest for digest, name in (line.split("  ", 1) for line in lines)}


def check(site: Path) -> int:
    """Fail on any file that is not an expected, public, synthetic page asset."""
    found = hashes(site)
    for name in found:
        path = site / name
        body = path.read_bytes()
        require(not path.is_symlink() and path.suffix in TYPES, f"Unexpected file type: {name}")
        require(path.suffix != ".json" or name.startswith("data/"), f"Unexpected data: {name}")
        if path.suffix == ".woff2":
            require(body.startswith(b"wOF2"), f"Not a font: {name}")
            continue
        body.decode("utf-8")
        require(b"\0" not in body, f"Binary content: {name}")
        leak = None if name == "third-party-notices.txt" else PRIVATE.search(body)
        require(leak is None, f"Private content in {name}: {leak[0][:40]!r}" if leak else "")
    require((site / "third-party-notices.txt").read_bytes() == NOTICES.read_bytes(), "Notices")
    recorded(site / "data")
    expected = manifest()
    changed = sorted(n for n in found.keys() | expected.keys() if found.get(n) != expected.get(n))
    require(not changed, f"Differs from the manifest: {changed[:5]}")
    return len(found)


def publish(site: Path, target: Path) -> None:
    """Lay out the files-only branch."""
    check(site)
    require(not target.exists(), "The branch folder already exists")
    shutil.copytree(site, target / "site")
    # Git must never change line endings, or the hashes stop matching.
    (target / ".gitattributes").write_bytes(b"* -text\n")
    for source in (STATIC / "render.yaml", STATIC / "README.md", MANIFEST, ROOT / "LICENSE"):
        shutil.copyfile(source, target / source.name)


def response_headers() -> dict[str, str]:
    service = yaml.safe_load((STATIC / "render.yaml").read_text(encoding="utf-8"))["services"][0]
    return {item["name"]: item["value"] for item in service["headers"]}


def handler(site: Path) -> type[SimpleHTTPRequestHandler]:
    headers = response_headers()

    class Files(SimpleHTTPRequestHandler):
        """A stand-in for a static host. It refuses writes, unlike Render."""

        def __init__(self, *args: object, **kwargs: object) -> None:
            super().__init__(*args, directory=str(site), **kwargs)  # type: ignore[arg-type,misc]

        def reply(self, body: bool) -> None:
            path = Path(self.translate_path(self.path))
            path = path / "index.html" if path.is_dir() else path
            status = 200 if path.is_file() else 404
            path = path if status == 200 else site / "404.html"
            data = path.read_bytes()
            self.send_response(status)
            self.send_header("Content-Type", self.guess_type(str(path)))
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if body:
                with suppress(ConnectionError):  # The browser moved on
                    self.wfile.write(data)

        def do_GET(self) -> None:
            self.reply(True)

        def do_HEAD(self) -> None:
            self.reply(False)

        def refuse(self) -> None:
            self.close_connection = True
            self.send_response(405)
            self.send_header("Content-Length", "0")
            self.end_headers()

        do_POST = do_PUT = do_PATCH = do_DELETE = refuse

        def end_headers(self) -> None:
            for name, value in headers.items():
                self.send_header(name, value)
            super().end_headers()

        def log_message(self, *args: object) -> None:
            pass

    return Files


class Visitor:
    """Plain requests to one origin. Connection faults are retried and counted, never hidden."""

    def __init__(self, url: str, pause: float = 1) -> None:
        self.origin = urlsplit(url)
        self.pause = pause
        self.retries = 0

    def call(self, path: str, method: str = "GET", body: bytes | None = None) -> Reply:
        kind = HTTPSConnection if self.origin.scheme == "https" else HTTPConnection
        for attempt in range(8):
            connection = kind(self.origin.netloc, timeout=30)
            try:
                connection.request(method, path, body, {"Content-Type": "application/json"})
                reply = connection.getresponse()
                headers = {name.lower(): value for name, value in reply.getheaders()}
                return reply.status, headers, reply.read()
            except (OSError, HTTPException):
                if attempt == 7:
                    raise
                self.retries += 1
                time.sleep(self.pause)
            finally:
                connection.close()
        raise AssertionError("unreachable")


def attempt_writes(visitor: Visitor, token: str) -> tuple[Counter[str], list[str]]:
    """Try to change, delete and create files. The replies are only recorded.

    A host may answer a write with an empty 200 and do nothing, or refuse it and still act. Neither
    reply says what happened to the files, so the caller has to read the files again.
    """
    replies: Counter[str] = Counter()
    created = []
    body = json.dumps({"probe": token}).encode()
    existing = ("/", "/data/runs.json", "/data/sample.json", "/findings/", "/api/runs")
    for method in WRITES:
        new = [f"/probe-{token}-{method}.txt", f"/data/probe-{token}-{method}.json"]
        created += new
        for path in (*existing, *new):
            status, _, data = visitor.call(path, method, body)
            replies[f"{method} {status} {'with a body' if data else 'empty'}"] += 1
    return replies, created


def probe(url: str, settle: float = 330, pause: float = 1) -> dict[str, dict[str, object]]:
    """Compare a running site with the manifest before and after synthetic write attempts.

    A shared cache can hide a change, so a copy counts only if it is newer than the last write.
    Copies that are too old are read again until `settle` seconds have passed.
    """
    visitor = Visitor(url, pause)
    call = visitor.call
    expected = manifest()
    address = {name: "/" + quote(name) for name in expected}
    pages = ["index.html", *(name for name in expected if name.endswith("/index.html"))]
    address |= {name: "/" + quote(name.removesuffix("index.html")) for name in pages}

    def same(name: str, status: int, data: bytes) -> bool:
        missing = name in {"404.html", "404/index.html", "_not-found/index.html"}
        good = status == 200 or (missing and status == 404)
        return good and hashlib.sha256(data).hexdigest() == expected[name]

    def differs(name: str) -> bool:
        status, _, data = call(address[name])
        return not same(name, status, data)

    checks: dict[str, object] = {"every file matches": not [n for n in expected if differs(n)]}
    headers = call("/")[1]
    wanted = response_headers()
    checks["security headers"] = all(headers.get(k.lower()) == v for k, v in wanted.items())
    status, _, body = call("/not-a-page")
    checks["unknown address"] = status == 404 and same("404.html", status, body)
    hidden = ("/api/runs", "/api/reports/replay", "/readyz", "/v1/runs", "/demo.db", "/.env")
    checks["no server route"] = all(call(path)[0] == 404 for path in hidden)

    token = secrets.token_hex(8)
    replies, created = attempt_writes(visitor, token)
    written = time.monotonic()
    waiting, changed = set(expected), set()
    while waiting:
        for name in sorted(waiting):
            status, headers, data = call(address[name])
            elapsed = time.monotonic() - written
            if not same(name, status, data):
                changed.add(name)
            # The Age header is how long a cache has held this copy. Without it, the copy is new.
            if name in changed or "age" not in headers or int(headers["age"]) + 1 < elapsed:
                waiting.discard(name)
        if not waiting or time.monotonic() - written >= settle:
            break
        time.sleep(min(15, settle))
    appeared = [path for path in created if call(path)[0] != 404]
    checks["files unchanged after writes"] = not changed and not waiting
    checks["no file created by writes"] = not appeared
    return {
        "checks": checks,
        "observed": {
            "files compared": len(expected),
            "write attempts": sum(replies.values()),
            "write replies, not proof of anything": dict(sorted(replies.items())),
            "changed files": sorted(changed),
            "created files": appeared,
            "files seen only as older cached copies": sorted(waiting),
            "seconds until every copy was newer than the writes": round(time.monotonic() - written),
            "connection retries": visitor.retries,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = ("record", "build", "seal", "check", "publish", "serve", "probe")
    parser.add_argument("action", choices=actions)
    parser.add_argument("paths", nargs="+", help="Files or folders. For probe, the site address")
    parser.add_argument("--port", type=int, default=3212)
    parser.add_argument("--settle", type=float, default=330, help="Seconds to outwait a cache")
    args = parser.parse_args()
    if args.action == "probe":
        report = probe(args.paths[0], args.settle)
        print(json.dumps(report, indent=1))
        return int(not all(report["checks"].values()))
    first = Path(args.paths[0])
    if args.action == "record":
        record(first)
    elif args.action == "build":
        build(first)
    elif args.action == "seal":
        lines = (f"{digest}  {name}\n" for name, digest in hashes(first).items())
        MANIFEST.write_text("".join(lines), encoding="utf-8", newline="\n")
        print(check(first), "files sealed")
    elif args.action == "check":
        print(check(first), "files match the manifest and contain only public content")
    elif args.action == "publish":
        publish(first, Path(args.paths[1]))
    else:
        ThreadingHTTPServer(("127.0.0.1", args.port), handler(first.resolve())).serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
