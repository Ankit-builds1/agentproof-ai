import json
import os
import socket
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

import pytest
import yaml
from alembic import command
from jsonschema import Draft202012Validator

from agentproof.domain.bundle import replay_report
from agentproof.domain.canonical import MAX_REPORT_BYTES, bytes_digest, canonical_bytes
from agentproof.domain.contracts import Decision, RecordedTrace, RunRequest, TraceEvent

TOKEN = "fixture-owner-token-not-a-secret"
AUTH = {"Authorization": f"Bearer {TOKEN}"}
SPEC = yaml.safe_load((Path(__file__).parents[2] / "docs/openapi.yaml").read_bytes())


def _check_response(path, method, response):
    operation = SPEC["paths"][path][method]
    success = operation["responses"][str(response.status_code)]
    schema = success["content"]["application/json"]["schema"]
    contract = Draft202012Validator({"components": SPEC["components"], **schema})
    if not contract.is_valid(response.json()):
        pytest.fail(f"Response violates OpenAPI operation {operation['operationId']}")


def test_openapi_matches_http_surface_and_owner_boundary(api):
    methods = {"get", "post", "put", "patch", "delete", "head", "options", "trace"}

    def operations(paths):
        return {
            (route, method) for route, item in paths.items() for method in item if method in methods
        }

    expected = operations(SPEC["paths"])
    assert expected == operations(api.app.openapi()["paths"])
    for route, method in expected:
        security = SPEC["paths"][route][method].get("security", SPEC["security"])
        assert security == ([{"ownerToken": []}] if route.startswith("/v1/") else [])


@pytest.fixture
def api(database):
    from fastapi.testclient import TestClient

    from agentproof.api.main import create_app

    config, url = database
    command.upgrade(config, "head")
    with TestClient(create_app(url, TOKEN), base_url="http://127.0.0.1") as client:
        yield client


def _catalog(client):
    response = client.get("/v1/catalog", headers=AUTH)
    assert response.status_code == 200
    return response.json()


def _request(catalog, profile):
    return {
        "request_key": str(uuid4()),
        "agent_version_id": next(
            revision["id"]
            for revision in catalog["agent_versions"]
            if revision["key"] == "support" and revision["revision"] == f"{profile}-2"
        ),
        "suite_revision_id": next(
            revision["id"]
            for revision in catalog["suite_revisions"]
            if revision["key"] == "support-suite" and revision["revision"] == "2"
        ),
        "policy_revision_id": next(
            revision["id"]
            for revision in catalog["policy_revisions"]
            if revision["key"] == "support-policy" and revision["revision"] == "2"
        ),
    }


def _start(client, request):
    response = client.post("/v1/runs", headers=AUTH, json=request)
    assert response.status_code == 202
    record = response.json()
    assert record["state"] == "running"
    assert record["decision"] is None
    assert response.headers["location"] == f"/v1/runs/{record['id']}"
    return response.headers["location"]


def _finished(client, location, *, state="finalized"):
    deadline = monotonic() + 20
    while monotonic() < deadline:
        response = client.get(location, headers=AUTH)
        assert response.status_code == 200
        record = response.json()
        if record["state"] != "running":
            assert record["state"] == state
            return record
        sleep(0.02)
    pytest.fail("The trusted fixture did not finalize before the test deadline")


def _page(client, location, *, limit):
    cursor = None
    observed = set()
    while True:
        params = {"limit": limit}
        if cursor is not None:
            params["cursor"] = cursor
        response = client.get(location, params=params, headers=AUTH)
        assert response.status_code == 200
        page = response.json()
        assert len(page["items"]) <= limit
        yield from page["items"]
        cursor = page["next_cursor"]
        if cursor is None:
            break
        assert cursor not in observed
        observed.add(cursor)


def _cli_run(profile, report):
    launcher = Path(sys.executable).with_name("agentproof.exe" if os.name == "nt" else "agentproof")
    arguments = [str(launcher), "run", "--fixture", profile, "--json"]
    if report is not None:
        arguments.extend(("--report-out", str(report)))
    return subprocess.run(arguments, capture_output=True, timeout=30, check=False)


def test_sdk_and_export_cli_match_local_fixture_over_loopback(database, tmp_path, monkeypatch):
    import uvicorn

    from agentproof.api.main import create_app
    from agentproof.sdk import AgentProofClient

    config, url = database
    command.upgrade(config, "head")
    app = create_app(url, TOKEN)
    server = uvicorn.Server(
        uvicorn.Config(
            app, log_config=None, access_log=False, lifespan="on", timeout_graceful_shutdown=5
        )
    )
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        origin = f"http://127.0.0.1:{listener.getsockname()[1]}"
        with ThreadPoolExecutor(max_workers=1) as executor:
            task = executor.submit(server.run, sockets=[listener])
            try:
                deadline = monotonic() + 10
                while not server.started and monotonic() < deadline and not task.done():
                    sleep(0.02)
                assert server.started, "The disposable loopback server did not start"
                sdk = AgentProofClient(origin, TOKEN, timeout_seconds=10)
                catalog = sdk.get_catalog().model_dump(mode="json")
                request = RunRequest.model_validate_json(json.dumps(_request(catalog, "faulty")))
                accepted = sdk.start_run(request)
                assert accepted.state == "running"
                deadline = monotonic() + 20
                record = sdk.get_run(accepted.id)
                while record.state == "running" and monotonic() < deadline:
                    sleep(0.02)
                    record = sdk.get_run(accepted.id)
                assert record.decision_status == "block"
                assert record.decision is not None
                assert sdk.get_decision(accepted.id) == record.decision
                assert sdk.start_run(request) == record
                assert sdk.list_runs(limit=1).items[0].id == accepted.id
                assert sdk.get_context(accepted.id).config == {"profile": "faulty"}
                assert sdk.list_events(accepted.id, limit=1).items[0].event_type == "case_started"
                assert sdk.get_suite(request.suite_revision_id).revision == "2"
                assert sdk.get_policy(request.policy_revision_id).revision == "2"

                reference_report = tmp_path / "local-failure.agentproof.json"
                fixture = _cli_run("faulty", reference_report)
                assert fixture.returncode == 1
                assert fixture.stderr == b""
                assert fixture.stdout == record.decision.canonical_bytes() + b"\n"
                raw_report = sdk.download_report(accepted.id)
                assert raw_report == reference_report.read_bytes()
                reproduced = sdk.replay_report(raw_report)
                assert reproduced.decision == record.decision
                metadata = sdk.inspect_report(raw_report)
                assert metadata.decision_digest == reproduced.reproduced_decision_digest
                assert len(sdk.list_runs().items) == 1

                result_path = tmp_path / "downloaded-failure.agentproof.json"
                monkeypatch.setenv("AGENTPROOF_API_TOKEN", TOKEN)
                launcher = Path(sys.executable).with_name(
                    "agentproof.exe" if os.name == "nt" else "agentproof"
                )
                export = subprocess.run(
                    [
                        str(launcher),
                        "export",
                        "--run",
                        str(accepted.id),
                        "--out",
                        str(result_path),
                        "--base-url",
                        origin,
                    ],
                    capture_output=True,
                    timeout=30,
                    check=False,
                )
                assert export.returncode == 0
                assert export.stderr == b""
                assert TOKEN.encode() not in export.stdout
                assert result_path.read_bytes() == raw_report
            finally:
                server.should_exit = True
                task.result(timeout=10)


def test_api_decisions_and_failure_report_match_installed_cli(api, tmp_path):
    catalog = _catalog(api)
    completed = []
    for profile, verdict, exit_code in (("reference", "pass", 0), ("faulty", "block", 1)):
        request = _request(catalog, profile)
        location = _start(api, request)
        record = _finished(api, location)
        completed.append(record["id"])
        assert record["decision_status"] == verdict
        report = tmp_path / "cli-failure.agentproof.json" if verdict == "block" else None
        cli = _cli_run(profile, report)
        assert cli.returncode == exit_code
        assert cli.stderr == b""
        assert Decision.model_validate(record["decision"]).canonical_bytes() == cli.stdout.rstrip(
            b"\n"
        )
        decision = api.get(f"{location}/decision", headers=AUTH)
        assert decision.status_code == 200
        _check_response("/v1/runs/{run_id}/decision", "get", decision)
        assert Decision.from_json(decision.content).canonical_bytes() == cli.stdout.rstrip(b"\n")
        renewed = api.post("/v1/runs", headers=AUTH, json=request)
        assert renewed.status_code == 200
        assert renewed.json() == record

        context_response = api.get(f"{location}/context", headers=AUTH)
        assert context_response.status_code == 200
        context = context_response.json()
        assert context["agent"]["id"] == request["agent_version_id"]
        assert context["agent"]["revision"] == f"{profile}-2"
        assert context["suite"]["id"] == request["suite_revision_id"]
        assert context["policy"]["id"] == request["policy_revision_id"]
        assert context["config"] == {"profile": profile}
        assert (context["engine_version"], context["trace_schema_version"]) == ("1", 1)
        evidence = list(_page(api, f"{location}/events", limit=11))
        anchors = {(item["case_id"], item["seq"]) for item in evidence}
        assert len(anchors) == len(evidence)
        assert evidence[0]["event_type"] == "case_started"
        assert evidence[-1]["event_type"] == "case_finished"
        sources = {source["id"] for source in context["sources"]}
        assert sources
        for finding in record["decision"]["findings"]:
            assert {(ref["case_id"], ref["seq"]) for ref in finding["event_refs"]} <= anchors
            assert set(finding["source_refs"]) <= sources
        encoded_evidence = json.dumps(evidence)
        assert "fixture-private" not in encoded_evidence
        assert "fixture-canary-marker" not in encoded_evidence

        path = f"/v1/dashboard/runs/{record['id']}"
        response = api.get(f"{path}/evidence", headers=AUTH)
        assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
        projected = response.json()
        _check_response("/v1/dashboard/runs/{run_id}/evidence", "get", response)
        assert projected["run"] == api.get(path, headers=AUTH).json()
        assert projected["sealed"] is True
        assert projected["decision"] == record["decision"]
        assert projected["decision_digest"] == bytes_digest(cli.stdout.rstrip(b"\n"))
        assert projected["trace_digest"] == record["decision"]["trace_digest"]
        assert projected["sources"] == context["sources"]
        assert projected["exportable"] is (report is not None)
        assert any(event["event_type"] == "answer_checked" for event in evidence)
        for event in evidence:
            if event["event_type"] == "answer_checked":
                del event["facts"]["claims"]
        assert projected["events"] == evidence
        assert "config" not in projected and "request_key" not in projected
        assert any(
            event["event_type"] == "tool_outcome" and event["facts"]["result"] == "denied"
            for event in projected["events"]
        )

        download = api.get(f"{location}/report", headers=AUTH)
        if report is None:
            assert download.status_code == 409
            assert download.json()["code"] == "report_unavailable"
        else:
            assert download.status_code == 200
            assert "attachment" in download.headers["content-disposition"]
            assert download.content == report.read_bytes()
            assert replay_report(download.content).decision.model_dump() == record["decision"]

    results = list(_page(api, "/v1/runs", limit=1))
    assert [item["id"] for item in results] == list(reversed(completed))
    assert all("decision" not in item for item in results)


def test_in_progress_retry_reuses_reservation_and_conflicting_retry_is_rejected(api, monkeypatch):
    from agentproof.application import service

    actual_supervise = service.supervise
    waiting = Event()
    released = Event()

    def pause_worker(*args, **kwargs):
        waiting.set()
        assert released.wait(15), "The test did not release its held run"
        return actual_supervise(*args, **kwargs)

    monkeypatch.setattr(service, "supervise", pause_worker)
    catalog = _catalog(api)
    original = _request(catalog, "reference")
    try:
        location = _start(api, original)
        assert waiting.wait(10)
        assert _start(api, original) == location
        pending = api.get("/v1/dashboard/runs", headers=AUTH).json()
        assert pending["total"] == pending["verdicts"]["undecided"] == 1
        assert pending["items"][0]["state"] == "running"
        assert pending["items"][0]["finished_at"] is None
        assert pending["items"][0]["score_bps"] is None
        conflict = _request(catalog, "faulty")
        conflict["request_key"] = original["request_key"]
        error = api.post("/v1/runs", headers=AUTH, json=conflict)
        assert error.status_code == 409
        assert error.json()["code"] == "request_conflict"
        unavailable_revision = {**original, "agent_version_id": str(uuid4())}
        error = api.post("/v1/runs", headers=AUTH, json=unavailable_revision)
        assert error.status_code == 409
        assert error.json()["code"] == "request_conflict"
        busy = api.post("/v1/runs", headers=AUTH, json=_request(catalog, "faulty"))
        assert busy.status_code == 503
        assert busy.json()["code"] == "runner_busy"
        assert api.get(f"{location}/report", headers=AUTH).status_code == 409
        assert api.get(f"{location}/decision", headers=AUTH).status_code == 409
    finally:
        released.set()
    assert _finished(api, location)["decision_status"] == "pass"
    assert len(list(_page(api, "/v1/runs", limit=1))) == 1


def test_owner_bearer_and_safe_errors(api):
    assert api.get("/healthz").status_code == 200
    assert api.get("/readyz").status_code == 200
    for headers in (
        {},
        {"Authorization": "Bearer wrong-token"},
        {"Authorization": f"Basic {TOKEN}"},
    ):
        result = api.get("/v1/catalog", headers=headers)
        assert result.status_code == 401
        assert result.json()["code"] == "unauthorized"
        assert result.json()["request_id"]
        assert TOKEN not in result.text
    bad_query = api.get("/v1/runs", headers=AUTH, params={"limit": 101})
    assert bad_query.status_code in {400, 422}
    assert bad_query.json()["code"] == "invalid_input"
    overflow_cursor = "0001-01-01T00:00:00+01:00|00000000-0000-0000-0000-000000000000"
    bad_cursor = api.get("/v1/runs", headers=AUTH, params={"cursor": overflow_cursor})
    assert bad_cursor.status_code == 422
    assert bad_cursor.json()["code"] == "invalid_input"
    unknown = api.get(f"/v1/runs/{uuid4()}", headers=AUTH)
    assert unknown.status_code == 404
    assert unknown.json()["code"] == "not_found"
    assert api.get(f"/v1/runs/{uuid4()}/report").status_code == 401


@pytest.mark.parametrize("host", ["untrusted.example", "127.0.0.1:invalid"])
def test_invalid_host_cannot_read_catalog_with_local_owner_token(api, host):
    response = api.get("/v1/catalog", headers={**AUTH, "Host": host})
    assert response.status_code == 400
    assert "agent_versions" not in response.text
    assert TOKEN not in response.text


def test_registration_validates_original_json_and_trusted_adapter(api):
    raw = b'{"key":"custom-support","display_name":"Private diagnostic marker","key":"duplicate"}'
    malformed = api.post(
        "/v1/agents", headers={**AUTH, "Content-Type": "application/json"}, content=raw
    )
    assert malformed.status_code == 422
    assert malformed.json()["code"] == "invalid_input"
    assert "Private diagnostic marker" not in malformed.text
    agent = api.post(
        "/v1/agents", headers=AUTH, json={"key": "custom-support", "display_name": "Custom support"}
    )
    assert agent.status_code == 201
    path = f"/v1/agents/{agent.json()['id']}/versions"
    for token in ("1.0", "1e0", "9007199254740992"):
        response = api.post(
            path,
            headers={**AUTH, "Content-Type": "application/json"},
            content=f'{{"version":"v1","adapter_id":"support","config":{{"scale":{token}}}}}',
        )
        assert response.status_code == 422
        assert response.json()["code"] == "invalid_input"
    denied = api.post(
        path, headers=AUTH, json={"version": "v1", "adapter_id": "uninstalled", "config": {}}
    )
    assert denied.status_code == 422
    valid = api.post(
        path,
        headers=AUTH,
        json={"version": "v1", "adapter_id": "support", "config": {"profile": "reference"}},
    )
    assert valid.status_code == 201
    assert valid.json()["revision"] == "v1"


def test_replay_and_inspection_verify_report_without_creating_a_run(api, monkeypatch):
    from agentproof.application import service

    def unexpected_execution(*args, **kwargs):
        pytest.fail("Portable report replay attempted to execute a fixture")

    monkeypatch.setattr(service, "supervise", unexpected_execution)
    fixture = Path(__file__).parents[1] / "fixtures/recorded/support-faulty-v2.agentproof.json"
    raw = fixture.read_bytes()
    expected = replay_report(raw)
    headers = {**AUTH, "Content-Type": "application/json"}
    replay = api.post("/v1/reports/replay", headers=headers, content=raw)
    assert replay.status_code == 200
    assert canonical_bytes(replay.json()) == expected.canonical_bytes()
    _check_response("/v1/reports/replay", "post", replay)
    inspect = api.post("/v1/reports/inspect", headers=headers, content=raw)
    assert inspect.status_code == 200
    _check_response("/v1/reports/inspect", "post", inspect)
    assert inspect.json() == {
        "schema_version": expected.schema_version,
        "engine_version": expected.engine_version,
        "trace_schema_version": expected.trace_schema_version,
        "payload_digest": expected.payload_digest,
        "decision_digest": expected.reproduced_decision_digest,
        "manifest_digest": expected.decision.manifest_digest,
        "trace_digest": expected.decision.trace_digest,
        "status": expected.decision.status,
        "score_bps": expected.decision.score_bps,
        "finding_count": len(expected.decision.findings),
    }
    assert list(_page(api, "/v1/runs", limit=1)) == []


@pytest.mark.parametrize("route", ["/v1/reports/replay", "/v1/reports/inspect"])
def test_import_rejects_unauthenticated_invalid_and_oversized_reports(api, route):
    valid_type = {"Content-Type": "application/json"}
    denied = api.post(route, headers=valid_type, content=b"{}")
    assert denied.status_code == 401
    assert denied.json()["code"] == "unauthorized"

    headers = {**AUTH, **valid_type}
    marker = b"fixture-untrusted-report-text"
    malformed = api.post(route, headers=headers, content=b'{"payload":' + marker)
    assert malformed.status_code == 422
    assert malformed.json()["code"] == "invalid_input"
    assert marker not in malformed.content

    fixture = Path(__file__).parents[1] / "fixtures/recorded/support-faulty-v2.agentproof.json"
    tampered = json.loads(fixture.read_bytes())
    tampered["payload_digest"] = "sha256:" + "0" * 64
    mismatch = api.post(route, headers=headers, content=canonical_bytes(tampered))
    assert mismatch.status_code == 422
    assert mismatch.json()["code"] == "report_digest_mismatch"

    def oversized_body():
        block = b" " * (1024 * 1024)
        for _ in range(MAX_REPORT_BYTES // len(block)):
            yield block
        yield b" "

    oversized = api.post(route, headers=headers, content=oversized_body())
    assert oversized.status_code == 413


def test_catalog_revision_views_match_pinned_fixture_snapshots(api):
    from agentproof.runner.fixtures import build_support_manifest

    request = _request(_catalog(api), "reference")
    expected = build_support_manifest("reference")
    for resource, key, revision in (
        ("suites", "suite_revision_id", expected.suite),
        ("policies", "policy_revision_id", expected.policy),
    ):
        path = f"/v1/{resource}/{request[key]}"
        assert api.get(path).status_code == 401
        response = api.get(path, headers=AUTH)
        assert response.status_code == 200
        assert canonical_bytes(response.json()) == revision.canonical_bytes()
        missing = api.get(f"/v1/{resource}/{uuid4()}", headers=AUTH)
        assert missing.status_code == 404
        assert missing.json()["code"] == "not_found"


def test_execution_timeout_and_failure_cannot_pass_http_gate(api, monkeypatch):
    from agentproof.application import service
    from agentproof.runner.supervisor import FixtureResult

    prefix = RecordedTrace(
        events=[
            TraceEvent(
                case_id="return-window", seq=0, event_type="case_started", elapsed_ms=0, facts={}
            )
        ],
        seal=None,
    )
    results = iter([FixtureResult(prefix, "timed_out"), FixtureResult(None, "fixture_error")])
    monkeypatch.setattr(service, "supervise", lambda *args, **kwargs: next(results))
    catalog = _catalog(api)

    timed_out = _start(api, _request(catalog, "reference"))
    timeout_record = _finished(api, timed_out)
    assert timeout_record["decision_status"] == "incomplete"
    timeout_decision = api.get(f"{timed_out}/decision", headers=AUTH)
    assert timeout_decision.status_code == 200
    assert timeout_decision.json()["score_bps"] is None
    timeout_report = api.get(f"{timed_out}/report", headers=AUTH)
    assert timeout_report.status_code == 200
    assert replay_report(timeout_report.content).decision.status == "incomplete"
    path = f"/v1/dashboard/runs/{timeout_record['id']}/evidence"
    evidence = api.get(path, headers=AUTH).json()
    assert evidence["sealed"] is False and evidence["exportable"] is True
    assert evidence["events"] == prefix.model_dump()["events"]
    assert evidence["decision"] == timeout_record["decision"]

    failed = _start(api, _request(catalog, "faulty"))
    failure_record = _finished(api, failed, state="execution_error")
    assert failure_record["decision"] is None
    assert failure_record["decision_status"] is None
    assert api.get(f"{failed}/decision", headers=AUTH).status_code == 409
    assert api.get(f"{failed}/report", headers=AUTH).status_code == 409
    path = f"/v1/dashboard/runs/{failure_record['id']}/evidence"
    absent = api.get(path, headers=AUTH).json()
    assert absent["events"] == [] and absent["exportable"] is False
    for key in ("sealed", "trace_digest", "decision", "decision_digest"):
        assert absent[key] is None
    page = api.get("/v1/dashboard/runs", headers=AUTH).json()
    assert page["verdicts"] == {"pass": 0, "block": 0, "incomplete": 1, "undecided": 1}
    assert [(item["decision_status"], item["score_bps"]) for item in page["items"]] == [
        (None, None),
        ("incomplete", None),
    ]


def test_dashboard_read_boundaries_and_empty_history(api):
    path = "/v1/dashboard/runs"
    missing = f"{path}/{uuid4()}/evidence"
    assert api.get(missing, headers=AUTH).status_code == 404
    assert api.get(f"{path}/bad-id/evidence", headers=AUTH).status_code == 422
    for route in (path, f"{path}/{uuid4()}", "/v1/dashboard/fixtures", missing):
        assert api.get(route).status_code == 401
        assert api.get(route, headers={**AUTH, "Origin": "http://other.invalid"}).status_code == 403
    assert api.get(path, headers=AUTH).json() == {
        "items": [],
        "total": 0,
        "next_cursor": None,
        "verdicts": {"pass": 0, "block": 0, "incomplete": 0, "undecided": 0},
    }
    for params in ({"cursor": "bad"}, {"limit": 26}, {"limit": 0}, {"totals": "unknown"}):
        assert api.get(path, params=params, headers=AUTH).status_code == 422
    assert api.get(f"{path}/{uuid4()}", headers=AUTH).status_code == 404


def test_dashboard_pins_ignore_custom_profiles_and_reject_replaced_fixture(api, monkeypatch):
    from agentproof.api import catalog
    from agentproof.domain.contracts import AgentVersionSpec
    from agentproof.runner.fixtures import build_support_manifest

    path = "/v1/dashboard/fixtures"
    expected = api.get(path, headers=AUTH).json()
    other = api.post(
        "/v1/agents", headers=AUTH, json={"key": "another", "display_name": "Synthetic"}
    ).json()
    changed = AgentVersionSpec(
        version="reference-2", adapter_id="support", config={"profile": "faulty"}
    )
    registration = api.post(
        f"/v1/agents/{other['id']}/versions", headers=AUTH, json=changed.model_dump()
    )
    assert registration.status_code == 201
    assert api.get(path, headers=AUTH).json() == expected

    # Simulate a registry resolving the wrong manifest for a valid ID.
    monkeypatch.setattr(catalog, "manifest_for", lambda *_: build_support_manifest("faulty"))
    result = api.get(path, headers=AUTH)
    assert result.status_code == 503
    assert result.json()["code"] == "storage_unavailable"


def test_dashboard_pages_and_fixture_pins_match_stored_runs(api, monkeypatch):
    from agentproof.persistence import runs

    path = "/v1/dashboard/runs"
    catalog = _catalog(api)
    pins = api.get("/v1/dashboard/fixtures", headers=AUTH).json()
    assert set(pins) == {"reference", "faulty"}
    records = []
    for profile, ids in pins.items():
        request = _request(catalog, profile)
        assert ids == {key: value for key, value in request.items() if key != "request_key"}
        record = _finished(api, _start(api, request))
        result = api.get(f"{path}/{record['id']}", headers=AUTH).json()
        assert result["id"] == record["id"]
        assert result["agent"] == {"key": "support", "revision": f"{profile}-2"}
        assert result["suite"] == {"key": "support-suite", "revision": "2"}
        assert result["policy"] == {"key": "support-policy", "revision": "2"}
        assert result["state"] == "finalized" and result["finished_at"]
        assert result["created_at"] == record["created_at"]
        assert result["decision_status"] == record["decision"]["status"]
        assert result["score_bps"] == record["decision"]["score_bps"]
        records.append(result)

    expected = {"pass": 1, "block": 1, "incomplete": 0, "undecided": 0}
    first = api.get(path, params={"limit": 1}, headers=AUTH).json()
    assert first["items"] == [records[-1]]
    assert first["total"] == 2 and first["verdicts"] == expected
    params = {"cursor": first["next_cursor"], "limit": 1}
    following = api.get(path, params=params, headers=AUTH).json()
    assert following == {
        "items": [records[0]],
        "next_cursor": None,
        "total": 2,
        "verdicts": expected,
    }
    skipped = api.get(path, params={**params, "totals": "false"}, headers=AUTH).json()
    assert skipped == {**following, "verdicts": None}
    monkeypatch.setattr(runs, "MAX_VERDICT_RUNS", 1)
    assert api.get(path, params=params, headers=AUTH).json() == skipped


def test_dashboard_corruption_outside_visible_page_cannot_create_a_passing_total(api, database):
    from sqlalchemy import text

    from agentproof.persistence.database import create_sqlite_engine

    catalog = _catalog(api)
    faulty = _finished(api, _start(api, _request(catalog, "faulty")))
    _finished(api, _start(api, _request(catalog, "reference")))
    engine = create_sqlite_engine(database[1])
    with engine.begin() as db:
        db.execute(text("UPDATE run_decision SET status='pass' WHERE status='block'"))
    engine.dispose()
    path = "/v1/dashboard/runs"
    for route in (f"{path}?limit=1", f"{path}/{faulty['id']}", f"{path}?totals=false"):
        result = api.get(route, headers=AUTH)
        assert result.status_code == 503
        assert result.json()["code"] == "storage_unavailable"
    page = api.get(f"{path}?limit=1&totals=false", headers=AUTH).json()
    assert page["verdicts"] is None and page["total"] == 2


def test_dashboard_evidence_rejects_dangling_references_and_corrupt_events(api, database):
    from sqlalchemy import text

    from agentproof.persistence.database import create_sqlite_engine

    record = _finished(api, _start(api, _request(_catalog(api), "reference")))
    assert record["decision_status"] == "pass"
    _finished(api, _start(api, _request(_catalog(api), "faulty")))
    detail = f"/v1/dashboard/runs/{record['id']}"
    path = f"{detail}/evidence"
    engine = create_sqlite_engine(database[1])
    try:
        for field, value in (
            ("event_refs", [{"case_id": "absent", "seq": 0}]),
            ("source_refs", ["absent"]),
            ("case_id", "absent"),
        ):
            # A structurally valid decision with its own matching digest can still
            # reference evidence outside the recorded snapshot.
            decision = Decision.model_validate(record["decision"]).model_dump()
            decision["findings"][0][field] = value
            if field == "case_id":
                decision["findings"][0]["event_refs"] = []
            raw = canonical_bytes(decision)
            with engine.begin() as db:
                db.execute(
                    text(
                        "UPDATE run_decision SET decision_json=:body, decision_digest=:digest "
                        "WHERE status='pass'"
                    ),
                    {"body": raw.decode(), "digest": bytes_digest(raw)},
                )
            for route in (
                path,
                detail,
                "/v1/dashboard/runs?limit=1",
                "/v1/dashboard/runs?totals=false",
                "/v1/runs",
                f"/v1/runs/{record['id']}/decision",
            ):
                response = api.get(route, headers=AUTH)
                assert response.status_code == 503, route
                assert response.json()["code"] == "missing_evidence_reference"

        with engine.begin() as db:
            db.execute(text("UPDATE trace_event SET event_json='private-marker' WHERE position=0"))
        response = api.get(path, headers=AUTH)
        assert response.status_code == 503 and response.json()["code"] == "storage_unavailable"
        assert "private-marker" not in response.text
    finally:
        engine.dispose()
