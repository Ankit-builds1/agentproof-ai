"""Run after the release Playwright tests. Only for the named, disposable CI pair."""

import hashlib
import json
import os
import subprocess
import time
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path

from ci.controls import EXPECTED
from ci.edge import edge
from release.acceptance import Site, accept

LOCAL = "ap08verify-agentproof-1"
DEMO = "ap08demo"


def docker(*args: str, stdin: str | None = None) -> str:
    return subprocess.run(
        ["docker", *args], input=stdin, text=True, stdout=subprocess.PIPE, timeout=90, check=True
    ).stdout.strip()


def request(
    port: int, path: str, method: str = "GET", expected: int = 200, **headers: str
) -> bytes:
    with closing(HTTPConnection("127.0.0.1", port, timeout=12)) as conn:
        conn.request(method, path, headers=headers)
        response = conn.getresponse()
        assert response.status == expected, (port, method, path, response.status)
        return response.read()


def ready(port: int) -> None:
    for _ in range(60):
        try:
            if json.loads(request(port, "/api/connection"))["status"] == "connected":
                return
        except (OSError, AssertionError):
            pass
        time.sleep(1)
    raise TimeoutError("No dashboard connection")


def records(port: int) -> dict[str, str]:
    page = json.loads(request(port, "/api/runs"))
    assert page["total"] == len(page["items"]) == 2
    decisions = {}
    for item in page["items"]:
        data = json.loads(request(port, "/api/runs/" + item["id"] + "/evidence"))
        assert data["sealed"] and data["events"]
        decisions[item["id"]] = data["decision_digest"]
    assert set(decisions.values()) == {control["digest"] for control in EXPECTED.values()}
    return decisions


def cold_start() -> None:
    """Check the demo over HTTPS with the CPU and memory of a free Render instance."""
    name, host = "ap08cold", "agentproof-demo.onrender.com"
    settings = ("AGENTPROOF_MODE=demo", "RENDER=true", "PORT=10000")
    flags = [arg for s in (*settings, "RENDER_EXTERNAL_HOSTNAME=" + host) for arg in ("-e", s)]
    limits = ("--cpus=0.1", "--memory=512m", "--read-only", "--tmpfs", "/tmp:rw,noexec")
    docker(
        "run",
        "-d",
        "--name",
        name,
        *limits,
        *flags,
        "-p",
        "127.0.0.1:3212:10000",
        "ap08demo:verify",
    )
    try:
        with edge(host, 3212) as (address, trusted):
            results = accept(Site(host, address, trusted), 240)
        print("Staged acceptance at 0.1 CPU " + json.dumps(results))
        assert not any(value is False for value in results.values())
        assert docker("inspect", "-f", "{{.RestartCount}} {{.State.OOMKilled}}", name) == "0 false"
    finally:
        docker("rm", "-f", name)


def verify() -> None:
    if os.environ.get("COMPOSE_PROJECT_NAME") != "ap08verify":
        raise RuntimeError("Only run on the disposable ap08verify project")
    assert docker("compose", "ps", "-q", "agentproof") == docker("inspect", "-f", "{{.Id}}", LOCAL)
    assert docker("inspect", "-f", "{{.Config.Image}}", DEMO) == "ap08demo:verify"
    browser_notice = Path("frontend/public/third-party-notices.txt").read_bytes()
    for container, port in ((LOCAL, 3210), (DEMO, 3211)):
        docker("exec", "-i", container, "python", "-", stdin=Path("release/inside.py").read_text())
        assert "8000/tcp" not in docker("port", container)
        assert request(port, "/third-party-notices.txt") == browser_notice
        for name in ("OS-NOTICES.txt", "PYTHON-NOTICES.txt"):
            original = Path("release/compliance", name).read_bytes()
            installed = docker("exec", container, "sha256sum", f"/srv/notices/{name}")
            assert installed.split()[0] == hashlib.sha256(original).hexdigest()
    saved = records(3210)
    public = records(3211)
    assert not saved.keys() & public.keys()
    request(3210, "/api/sample", expected=404)
    sample = json.loads(request(3211, "/api/sample"))
    assert sample["decision_digest"] == EXPECTED["faulty"]["digest"]
    request(3211, "/api/runs/" + next(iter(public)) + "/report", expected=403)
    host = "agentproof-demo.onrender.com"
    request(3211, "/api/connection", Host=host, Origin="https://" + host)
    request(3211, "/api/connection", Host="foreign.invalid", expected=403)
    request(3211, "/api/connection", Host=host, Origin="https://foreign.invalid", expected=403)
    for path in ("/", "/api/runs", "/api/reports/inspect", "/api/reports/replay", "/api/sample"):
        for verb in ("POST", "PUT", "PATCH", "DELETE"):
            request(3211, path, verb, 405)
    assert records(3211) == public
    print("Public write denial, host guards and both decision digests verified")
    demo = "AGENTPROOF_MODE=demo"
    hosted = (demo, "RENDER=true")
    invalid = (
        (),
        ("AGENTPROOF_MODE=local",),
        (demo, "PORT=8000"),
        (demo, "AGENTPROOF_API_TOKEN="),
        (demo, "AGENTPROOF_DATABASE_URL="),
        (demo, "AGENTPROOF_BASE_URL="),
        (*hosted, "PORT=10000"),
        (*hosted, f"RENDER_EXTERNAL_HOSTNAME={host}"),
        (*hosted, "PORT=10000", "RENDER_EXTERNAL_HOSTNAME=foreign.invalid"),
        (demo, "RENDER=false"),
    )
    cases = [["compose", "run", "--rm", "--no-deps", "agentproof"]]
    for settings in invalid:
        flags = [arg for setting in settings for arg in ("-e", setting)]
        cases.append(["run", "--rm", *flags, "ap08demo:verify"])
    cases.append(
        [
            "run",
            "--rm",
            "-e",
            "RENDER=true",
            "-e",
            "AGENTPROOF_MODE=local",
            "-e",
            "PORT=3000",
            "-e",
            f"RENDER_EXTERNAL_HOSTNAME={host}",
            "ap08verify-agentproof",
        ]
    )
    for args in cases:
        result = subprocess.run(["docker", *args], capture_output=True, timeout=45)
        assert result.returncode == 1 and b"Invalid container settings" in result.stderr
    docker("compose", "stop", "agentproof")
    assert docker("inspect", "-f", "{{.State.ExitCode}}", LOCAL) == "0"
    docker("compose", "up", "-d", "--wait", "--force-recreate", "--no-build")
    ready(3210)
    assert records(3210) == saved
    print("Mode, port and competing owner refused. Graceful stop and volume recovery verified")
    for name in ("node", "python"):
        # The demo runs with the Python supervisor at PID 1.
        docker(
            "exec",
            DEMO,
            "python",
            "-c",
            "import os,signal,pathlib; "
            "child=next(p for p in pathlib.Path('/proc/1/task/1/children').read_text().split() "
            f"if '{name}' in os.readlink('/proc/'+p+'/exe')); "
            "os.kill(int(child),signal.SIGTERM)",
        )
        assert docker("wait", DEMO) == "1"
        docker("start", DEMO)
        ready(3211)
    docker("stop", "-t", "30", DEMO)
    assert docker("inspect", "-f", "{{.State.ExitCode}}", DEMO) == "0"
    print("Both child failure paths and graceful demo shutdown verified")
    cold_start()


if __name__ == "__main__":
    verify()
