"""Bounded synchronous client for the local AgentProof HTTP service."""

import http.client
import ipaddress
import math
import re
import socket
from contextlib import suppress
from threading import Timer
from time import monotonic
from urllib.parse import urlencode, urlsplit
from uuid import UUID

from agentproof.domain.bundle import ReplayResult, ReportInspection, replay_report
from agentproof.domain.canonical import MAX_REPORT_BYTES
from agentproof.domain.contracts import (
    AgentSpec,
    AgentVersionSpec,
    Contract,
    Decision,
    PolicyRevision,
    RunRequest,
    SuiteRevision,
)
from agentproof.domain.errors import InvalidInput
from agentproof.sdk.models import (
    Catalog,
    ErrorResponse,
    EventPage,
    RevisionRef,
    RunContextView,
    RunPage,
    RunRecord,
)

_SAFE_CODES = frozenset(
    {
        "invalid_input",
        "unauthorized",
        "not_found",
        "request_conflict",
        "runner_busy",
        "report_unavailable",
        "storage_unavailable",
        "forbidden",
        "decision_unavailable",
        "request_too_large",
        "unsupported_report_version",
        "unsupported_evaluator_version",
        "unsupported_trace_version",
        "report_digest_mismatch",
        "replay_mismatch",
    }
)


class TransportError(Exception):
    """The local server could not deliver a usable response."""


class ApiError(Exception):
    """The server returned an HTTP error. Response messages remain private."""

    def __init__(self, status: int, code: str, request_id: UUID | None = None) -> None:
        self.status = status
        self.code = code
        self.request_id = request_id
        super().__init__(f"AgentProof API returned HTTP {status} ({code})")


def _local_origin(base_url: str) -> tuple[str, int]:
    try:
        origin = urlsplit(base_url)
        host = origin.hostname
        port = origin.port
        if (
            origin.scheme != "http"
            or host is None
            or origin.username is not None
            or origin.path not in {"", "/"}
            or "?" in base_url
            or "#" in base_url
            or any(ord(character) <= 32 for character in base_url)
            or port == 0
        ):
            raise ValueError
        if host.casefold() == "localhost":
            host = "127.0.0.1"
        address = ipaddress.ip_address(host)
        if not address.is_loopback:
            raise ValueError
    except ValueError:
        raise ValueError("Choose an HTTP loopback origin with no path or credentials.") from None
    return str(address), port if port is not None else 80


def _page_path(path: str, cursor: str | None, limit: int) -> str:
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Page size must be between 1 and 100.")
    fields: dict[str, str | int] = {"limit": limit}
    if cursor is not None:
        if not 1 <= len(cursor) <= 512:
            raise ValueError("Page cursor has an invalid length.")
        fields["cursor"] = cursor
    return f"{path}?{urlencode(fields)}"


def _uuid(value: UUID) -> str:
    if not isinstance(value, UUID):
        raise TypeError("Use a UUID for resource IDs.")
    return str(value)


class AgentProofClient:
    def __init__(self, base_url: str, token: str, *, timeout_seconds: float = 70.0) -> None:
        self._host, self._port = _local_origin(base_url)
        if not re.fullmatch(r"[A-Za-z0-9._~+/-]{1,512}=*", token) or len(token) > 512:
            raise ValueError("Supply a valid local owner token.")
        if not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 120:
            raise ValueError("Timeout must be between 0 and 120 seconds.")
        self._token = token
        self._timeout = timeout_seconds

    def _send(
        self, method: str, path: str, payload: bytes | None, deadline: float
    ) -> tuple[int, bytes]:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError
        connection = http.client.HTTPConnection(self._host, self._port, timeout=remaining)
        headers = {"Authorization": f"Bearer {self._token}", "Accept": "application/json"}
        if payload is not None:
            headers["Content-Type"] = "application/json"
        watchdog = None
        try:
            connection.connect()
            peer = connection.sock
            assert peer is not None

            def interrupt() -> None:
                with suppress(OSError):
                    peer.shutdown(socket.SHUT_RDWR)

            remaining = deadline - monotonic()
            if remaining <= 0:
                raise TimeoutError
            # Socket inactivity timeouts alone cannot bound a slowly streamed reply.
            watchdog = Timer(remaining, interrupt)
            watchdog.daemon = True
            watchdog.start()
            connection.request(method, path, body=payload, headers=headers)
            with connection.getresponse() as response:
                data = response.read(MAX_REPORT_BYTES + 1)
                if monotonic() >= deadline:
                    raise TimeoutError
                if len(data) > MAX_REPORT_BYTES:
                    raise TransportError("The local response exceeded its byte limit.")
                return response.status, data
        finally:
            if watchdog is not None:
                watchdog.cancel()
            connection.close()

    def _request(
        self,
        method: str,
        path: str,
        expected: tuple[int, ...],
        *,
        payload: bytes | None = None,
        idempotent: bool = False,
    ) -> bytes:
        deadline = monotonic() + self._timeout
        attempts = 2 if method == "GET" or idempotent else 1
        for attempt in range(attempts):
            now = monotonic()
            remaining = deadline - now
            if remaining <= 0:
                break
            last = attempt == attempts - 1
            try:
                # Leave part of the deadline available for a safe retry.
                status, data = self._send(
                    method, path, payload, deadline if last else now + remaining / 2
                )
            except (OSError, http.client.HTTPException):
                continue
            if status in expected:
                return data
            if status == 503 and not last:
                continue
            try:
                error = ErrorResponse.from_json(data)
            except InvalidInput:
                raise ApiError(status, "http_error") from None
            code = error.code if error.code in _SAFE_CODES else "http_error"
            raise ApiError(status, code, error.request_id)
        raise TransportError("The local AgentProof API could not be reached.")

    def _json[T: Contract](
        self,
        model: type[T],
        method: str,
        path: str,
        expected: tuple[int, ...],
        *,
        payload: bytes | None = None,
        idempotent: bool = False,
    ) -> T:
        raw = self._request(method, path, expected, payload=payload, idempotent=idempotent)
        try:
            return model.from_json(raw)
        except InvalidInput:
            raise TransportError("The local API returned an invalid response.") from None

    def register_agent(self, spec: AgentSpec) -> RevisionRef:
        return self._json(RevisionRef, "POST", "/v1/agents", (201,), payload=spec.canonical_bytes())

    def register_version(self, agent_id: UUID, spec: AgentVersionSpec) -> RevisionRef:
        return self._json(
            RevisionRef,
            "POST",
            f"/v1/agents/{_uuid(agent_id)}/versions",
            (201,),
            payload=spec.canonical_bytes(),
        )

    def get_catalog(self) -> Catalog:
        return self._json(Catalog, "GET", "/v1/catalog", (200,))

    def get_suite(self, revision_id: UUID) -> SuiteRevision:
        return self._json(SuiteRevision, "GET", f"/v1/suites/{_uuid(revision_id)}", (200,))

    def get_policy(self, revision_id: UUID) -> PolicyRevision:
        return self._json(PolicyRevision, "GET", f"/v1/policies/{_uuid(revision_id)}", (200,))

    def start_run(self, request: RunRequest) -> RunRecord:
        return self._json(
            RunRecord,
            "POST",
            "/v1/runs",
            (200, 202),
            payload=request.canonical_bytes(),
            idempotent=True,
        )

    def get_run(self, run_id: UUID) -> RunRecord:
        return self._json(RunRecord, "GET", f"/v1/runs/{_uuid(run_id)}", (200,))

    def get_decision(self, run_id: UUID) -> Decision:
        return self._json(Decision, "GET", f"/v1/runs/{_uuid(run_id)}/decision", (200,))

    def list_runs(self, *, cursor: str | None = None, limit: int = 25) -> RunPage:
        return self._json(RunPage, "GET", _page_path("/v1/runs", cursor, limit), (200,))

    def get_context(self, run_id: UUID) -> RunContextView:
        return self._json(RunContextView, "GET", f"/v1/runs/{_uuid(run_id)}/context", (200,))

    def list_events(self, run_id: UUID, *, cursor: str | None = None, limit: int = 25) -> EventPage:
        path = _page_path(f"/v1/runs/{_uuid(run_id)}/events", cursor, limit)
        return self._json(EventPage, "GET", path, (200,))

    def download_report(self, run_id: UUID) -> bytes:
        raw = self._request("GET", f"/v1/runs/{_uuid(run_id)}/report", (200,))
        try:
            replay_report(raw)
        except InvalidInput:
            raise TransportError("The local API returned an invalid portable report.") from None
        return raw

    def replay_report(self, raw: bytes) -> ReplayResult:
        if len(raw) > MAX_REPORT_BYTES:
            raise ValueError("The portable report exceeds its byte limit.")
        return self._json(ReplayResult, "POST", "/v1/reports/replay", (200,), payload=raw)

    def inspect_report(self, raw: bytes) -> ReportInspection:
        if len(raw) > MAX_REPORT_BYTES:
            raise ValueError("The portable report exceeds its byte limit.")
        return self._json(ReportInspection, "POST", "/v1/reports/inspect", (200,), payload=raw)
