"""Build the public snapshot from two fresh synthetic executions in isolation."""

import hashlib
import os
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from agentproof.api.dashboard import DashboardEvidence
from agentproof.api.main import create_app
from agentproof.domain.bundle import replay_report
from agentproof.domain.canonical import bytes_digest, canonical_bytes
from ci.controls import EXPECTED


def project(client: TestClient) -> dict[str, bytes]:
    """Retain only dashboard projections and a verified inspection summary."""
    rows: dict[str, bytes] = {}
    fixtures = client.get("/v1/dashboard/fixtures").raise_for_status().json()
    for name in ("reference", "faulty"):
        pins = fixtures[name]
        accepted = client.post("/v1/runs", json={**pins, "request_key": str(uuid4())})
        accepted.raise_for_status()
        detail = "/v1/dashboard/runs/" + accepted.json()["id"]
        deadline = monotonic() + 60
        while monotonic() < deadline:
            run = client.get(detail).raise_for_status()
            if run.json()["state"] != "running":
                break
            sleep(0.1)
        else:
            raise TimeoutError("Synthetic fixture failed to finish")

        path = detail + "/evidence"
        evidence = DashboardEvidence.model_validate_json(
            client.get(path).raise_for_status().content
        )
        decision = evidence.decision
        if not evidence.sealed or decision is None or evidence.run.state != "finalized":
            raise ValueError("Missing sealed synthetic decision")
        digest = bytes_digest(decision.canonical_bytes())
        observed = {
            "verdict": decision.status,
            "score_bps": decision.score_bps,
            "findings": len(decision.findings),
            "nonpassing": sum(item.outcome != "pass" for item in decision.findings),
            "digest": digest,
        }
        if observed != EXPECTED[name] or digest != evidence.decision_digest:
            raise ValueError("Unexpected release decision")
        rows[detail] = run.content
        rows[path] = evidence.model_copy(update={"exportable": False}).canonical_bytes()
        if name == "faulty":
            report = client.get(f"/v1/runs/{evidence.run.id}/report").raise_for_status()
            replay = replay_report(report.content)
            if not replay.original_decision_digest == replay.reproduced_decision_digest == digest:
                raise ValueError("Synthetic report replay mismatch")
            rows["/v1/demo/sample"] = canonical_bytes(
                {
                    "schema_version": replay.schema_version,
                    "trace_schema_version": replay.trace_schema_version,
                    "engine_version": replay.engine_version,
                    "payload_digest": replay.payload_digest,
                    "decision_digest": digest,
                    "original": decision.model_dump(mode="json"),
                    "agent": evidence.run.agent.model_dump(mode="json"),
                    "suite": evidence.run.suite.model_dump(mode="json"),
                    "policy": evidence.run.policy.model_dump(mode="json"),
                    "sealed": True,
                    "event_count": len(evidence.events),
                }
            )

    for path in (
        "/v1/runs?limit=1",
        "/v1/dashboard/runs?limit=5",
        "/v1/dashboard/runs?limit=5&totals=false",
    ):
        rows[path] = client.get(path).raise_for_status().content
    return rows


def build(directory: Path) -> None:
    if "AGENTPROOF_DATABASE_URL" in os.environ:
        raise ValueError("The snapshot build requires an isolated database")
    with TemporaryDirectory() as work:
        url = "sqlite:///" + (Path(work) / "fixtures.db").as_posix()
        config = Config("alembic.ini")
        config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
        command.upgrade(config, "head")
        token = secrets.token_urlsafe(36)
        with TestClient(create_app(url, token), base_url="http://127.0.0.1") as client:
            client.headers["Authorization"] = "Bearer " + token
            rows = project(client)

    snapshot = directory / "demo.db"
    snapshot.touch(exist_ok=False)
    with closing(sqlite3.connect(snapshot)) as db, db:
        db.execute("CREATE TABLE responses(path TEXT PRIMARY KEY, body BLOB NOT NULL)")
        db.executemany("INSERT INTO responses VALUES (?,?)", rows.items())
    digest = hashlib.sha256(snapshot.read_bytes()).hexdigest()
    (directory / "demo.sha256").write_text(digest, encoding="ascii")


if __name__ == "__main__":
    build(Path.cwd())
