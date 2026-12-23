"""Build, check and probe the public demo as plain files. Never starts an agent."""

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from collections.abc import Iterator
from contextlib import closing, suppress
from http.client import HTTPConnection, HTTPSConnection
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import yaml

from agentproof.domain.canonical import bytes_digest, canonical_bytes
from ci.controls import EXPECTED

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
        """A stand-in for a static host. It sends files and refuses every other method."""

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


def probe(url: str) -> Iterator[tuple[str, bool]]:
    """Compare a running site with the manifest. Sends only synthetic requests."""
    origin = urlsplit(url)
    kind = HTTPSConnection if origin.scheme == "https" else HTTPConnection

    def call(path: str, method: str = "GET") -> tuple[int, dict[str, str], bytes]:
        connection = kind(origin.netloc, timeout=30)
        body = b"{}" if method in WRITES else None
        connection.request(method, path, body=body, headers={"Content-Type": "application/json"})
        reply = connection.getresponse()
        headers = {name.lower(): value for name, value in reply.getheaders()}
        data = reply.read()
        connection.close()
        return reply.status, headers, data

    def same(path: str, digest: str) -> bool:
        status, _, data = call(path)
        return status == 200 and hashlib.sha256(data).hexdigest() == digest

    expected = manifest()

    def intact() -> bool:
        return all(
            same("/" + name.replace("[", "%5B").replace("]", "%5D"), digest)
            for name, digest in expected.items()
            if not name.endswith(".html")
        )

    yield "every file matches", intact()
    routes = [*PAGES, *(f"/{n.removesuffix('index.html')}" for n in expected if n[:5] == "runs/")]
    pages = [p for p in dict.fromkeys(routes) if p.endswith("/")]
    yield "every page matches", all(same(p, expected[p[1:] + "index.html"]) for p in pages)
    headers = call("/")[1]
    wanted = response_headers()
    yield "security headers", all(headers.get(k.lower()) == v for k, v in wanted.items())
    status, _, body = call("/not-a-page")
    missing = hashlib.sha256(body).hexdigest() == expected["404.html"]
    yield "unknown address", status == 404 and missing
    hidden = ("/api/runs", "/api/reports/replay", "/readyz", "/v1/runs", "/demo.db", "/.env")
    yield "no server route", all(call(path)[0] == 404 for path in hidden)
    # A static host has no handler to run. Accept any refusal, and require unchanged files after it.
    targets = ("/", "/data/runs.json", "/api/runs", "/api/reports/inspect")
    yield "writes refused", all(call(p, m)[0] >= 400 for p in targets for m in WRITES)
    yield "unchanged after writes", intact()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("record", "build", "seal", "check", "publish", "serve"))
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--port", type=int, default=3212)
    if sys.argv[1:2] == ["probe"]:
        results = dict(probe(sys.argv[2]))
        print(json.dumps(results, indent=1))
        return int(not all(results.values()))
    args = parser.parse_args()
    first = args.paths[0]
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
        publish(first, args.paths[1])
    else:
        ThreadingHTTPServer(("127.0.0.1", args.port), handler(first.resolve())).serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
