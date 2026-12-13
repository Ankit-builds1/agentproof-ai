import json
from contextlib import suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from time import monotonic, sleep
from uuid import uuid4

import pytest


def test_sdk_refuses_nonlocal_and_ambiguous_origins():
    from agentproof.sdk.client import AgentProofClient

    for url in (
        "http://example.com:8000",
        "http://localhost.example.com",
        "http://127.0.0.1@other.example.com",
        "http://127.0.0.1/api",
        "http://127.0.0.1/?token=value",
        "http://127.0.0.1/",
    ):
        if url == "http://127.0.0.1/":
            assert AgentProofClient(url, "synthetic-token")
        else:
            with pytest.raises(ValueError, match="loopback"):
                AgentProofClient(url, "synthetic-token")


def test_sdk_preserves_the_submission_key_and_never_follows_redirects(monkeypatch):
    from agentproof.domain.contracts import RunRequest
    from agentproof.sdk import client

    run = RunRequest(
        request_key=uuid4(),
        agent_version_id=uuid4(),
        suite_revision_id=uuid4(),
        policy_revision_id=uuid4(),
    )
    calls = []
    expected_id = uuid4()

    def send(self, method, path, payload, timeout):
        calls.append((method, path, payload))
        if len(calls) == 1:
            return 503, b""
        if len(calls) == 3:
            return 302, b"rejected-credential"
        return 202, json.dumps(
            {
                "id": str(expected_id),
                "state": "running",
                "agent_version_id": str(run.agent_version_id),
                "suite_revision_id": str(run.suite_revision_id),
                "policy_revision_id": str(run.policy_revision_id),
                "created_at": "2026-12-13T12:00:00Z",
                "decision_status": None,
                "decision": None,
            }
        ).encode()

    monkeypatch.setattr(client.AgentProofClient, "_send", send)
    sdk = client.AgentProofClient("http://localhost:8000", "synthetic-token")
    assert sdk.start_run(run).id == expected_id
    assert calls[0] == calls[1]
    assert json.loads(calls[0][2])["request_key"] == str(run.request_key)
    with pytest.raises(client.ApiError) as error:
        sdk.get_run(expected_id)
    assert error.value.status == 302
    assert "rejected-credential" not in str(error.value)
    assert len(calls) == 3


def test_inspection_rejects_negative_finding_count(monkeypatch):
    from agentproof.sdk import client

    digest = "sha256:" + "0" * 64

    def send(self, method, path, payload, timeout):
        return 200, json.dumps(
            {
                "schema_version": 1,
                "engine_version": "1",
                "trace_schema_version": 1,
                "status": "block",
                "score_bps": 0,
                "finding_count": -1,
                "manifest_digest": digest,
                "trace_digest": digest,
                "decision_digest": digest,
                "payload_digest": digest,
            }
        ).encode()

    monkeypatch.setattr(client.AgentProofClient, "_send", send)
    sdk = client.AgentProofClient("http://127.0.0.1:8000", "synthetic-token")
    with pytest.raises(client.TransportError, match="invalid response"):
        sdk.inspect_report(b"{}")


def test_sdk_enforces_deadline_during_a_slow_response():
    from agentproof.sdk import client

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.send_response(200)
            self.send_header("Content-Length", "40")
            self.end_headers()
            with suppress(OSError):
                for _ in range(40):
                    self.wfile.write(b"x")
                    self.wfile.flush()
                    sleep(0.025)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            sdk = client.AgentProofClient(
                f"http://127.0.0.1:{server.server_port}", "synthetic-token", timeout_seconds=0.2
            )
            started = monotonic()
            with pytest.raises(client.TransportError):
                sdk._request("POST", "/test", (200,))
            assert monotonic() - started < 0.8
        finally:
            server.shutdown()
            worker.join()


def test_register_is_not_retried_and_error_messages_are_not_exposed(monkeypatch):
    from agentproof.domain.contracts import AgentSpec
    from agentproof.sdk import client

    request_id = uuid4()
    calls = []

    def send(self, method, path, payload, timeout):
        calls.append(path)
        return 503, json.dumps(
            {
                "request_id": str(request_id),
                "code": "storage_unavailable",
                "message": "private-value",
            }
        ).encode()

    monkeypatch.setattr(client.AgentProofClient, "_send", send)
    sdk = client.AgentProofClient("http://127.0.0.1:8000", "synthetic-token")
    with pytest.raises(client.ApiError) as observed:
        sdk.register_agent(AgentSpec(key="support", display_name="Synthetic support"))
    assert calls == ["/v1/agents"]
    assert observed.value.request_id == request_id
    assert "private-value" not in str(observed.value)


def test_export_without_token_creates_no_file(tmp_path, monkeypatch, capsys):
    from agentproof.cli.run import main

    monkeypatch.delenv("AGENTPROOF_API_TOKEN", raising=False)
    out = tmp_path / "failure.agentproof.json"
    assert main(["export", "--run", str(uuid4()), "--out", str(out)]) == 2
    assert not out.exists()
    assert "AGENTPROOF_API_TOKEN" in capsys.readouterr().err
