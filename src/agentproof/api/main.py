"""Serve the local owner API over loopback."""

import os
import re
from asyncio import timeout
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from hmac import compare_digest
from threading import BoundedSemaphore
from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import uvicorn
from fastapi import APIRouter, FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from agentproof.api.catalog import (
    PackagedFixtures,
    check_version,
    get_catalog,
    manifest_for,
    packaged_fixtures,
    seed,
)
from agentproof.api.dashboard import DashboardPage, DashboardRun, dashboard_run
from agentproof.application.service import LocalRunService
from agentproof.domain.bundle import (
    ReplayResult,
    ReportInspection,
    build_report,
    inspect_result,
    replay_report,
)
from agentproof.domain.canonical import MAX_REPORT_BYTES, bytes_digest
from agentproof.domain.contracts import (
    AgentSpec,
    AgentVersionSpec,
    Contract,
    Decision,
    PolicyRevision,
    RunRequest,
    SuiteRevision,
)
from agentproof.domain.errors import (
    AgentProofError,
    Conflict,
    InvalidInput,
    NotFound,
    StorageUnavailable,
)
from agentproof.persistence.database import create_sqlite_engine
from agentproof.persistence.repositories import RegistryRepository
from agentproof.persistence.runs import RunnerBusy, RunRecord
from agentproof.runner.fixtures import build_support_manifest, resolve_fixture
from agentproof.sdk.models import (
    Catalog,
    EventPage,
    RevisionRef,
    RunContextView,
    RunPage,
    RunSummary,
    SourceRef,
)
from agentproof.sdk.models import RunRecord as WireRun

_LOOPBACK = {"127.0.0.1", "::1", "localhost"}
_ERRORS: dict[type[AgentProofError], tuple[int, str]] = {
    InvalidInput: (422, "Request inputs failed validation."),
    NotFound: (404, "The requested record was not found."),
    Conflict: (409, "The request conflicts with an existing record."),
    RunnerBusy: (503, "The local runner is busy."),
    StorageUnavailable: (503, "The local service is unavailable."),
}


class ReportUnavailable(AgentProofError):
    code = "report_unavailable"


class DecisionUnavailable(AgentProofError):
    code = "decision_unavailable"


class BodyTooLarge(InvalidInput):
    code = "request_too_large"


def _error(status: int, code: str, message: str) -> JSONResponse:
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
    return JSONResponse(
        {"code": code, "message": message, "request_id": str(uuid4())},
        status_code=status,
        headers=headers,
    )


async def _read_json(request: Request, limit: int) -> bytes:
    if (
        request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        != "application/json"
    ):
        raise InvalidInput("Expected a JSON request")
    raw = bytearray()
    try:
        async with timeout(15):
            async for chunk in request.stream():
                if len(raw) + len(chunk) > limit:
                    if limit == MAX_REPORT_BYTES:
                        raise BodyTooLarge
                    raise InvalidInput("Request body is too large")
                raw.extend(chunk)
    except TimeoutError:
        raise InvalidInput("Request body did not arrive in time") from None
    return bytes(raw)


async def _body[T: Contract](request: Request, model: type[T]) -> T:
    return model.from_json(await _read_json(request, 32 * 1024))


def _summary(record: RunRecord) -> WireRun:
    return WireRun(
        id=record.id,
        state=record.state,
        agent_version_id=record.agent_version_id,
        suite_revision_id=record.suite_revision_id,
        policy_revision_id=record.policy_revision_id,
        created_at=record.created_at,
        decision_status=record.decision.status if record.decision else None,
        decision=record.decision,
    )


def _before(cursor: str | None) -> tuple[datetime, UUID] | None:
    if cursor is None:
        return None
    try:
        stamp, key = cursor.split("|")
        time = datetime.fromisoformat(stamp)
        if time.tzinfo is None:
            raise ValueError
        return time.astimezone(UTC), UUID(key)
    except (ValueError, OverflowError):
        raise InvalidInput("Invalid run cursor") from None


def _offset(cursor: str | None, run_id: UUID, digest: str | None) -> int:
    if cursor is None:
        return 0
    try:
        source, trace, position = cursor.split("|")
        if (
            source != str(run_id)
            or trace != digest
            or not position.isascii()
            or not position.isdecimal()
        ):
            raise ValueError
        return int(position)
    except ValueError:
        raise InvalidInput("Invalid trace cursor") from None


def create_app(database_url: str, token: str) -> FastAPI:
    """Open a migrated file-backed database and require an explicit owner bearer."""
    if len(token) > 512 or not re.fullmatch(r"[A-Za-z0-9._~+/-]{1,512}=*", token):
        raise InvalidInput("Configure a valid owner bearer")
    expected = f"Bearer {token}".encode("ascii")
    engine = create_sqlite_engine(database_url)
    runner = LocalRunService(engine)
    registry = RegistryRepository(engine)
    replay_slot = BoundedSemaphore(1)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        def start() -> None:
            try:
                with engine.connect() as db:
                    if db.execute(
                        text("select version_num from alembic_version")
                    ).scalars().all() != ["0003_decisions"]:
                        raise StorageUnavailable("Migrate the local database to head")
            except SQLAlchemyError:
                raise StorageUnavailable("Migrate the local database to head") from None
            runner.__enter__()
            try:
                seed(registry)
            except BaseException:
                runner.__exit__(None, None, None)
                raise

        try:
            await run_in_threadpool(start)
            try:
                yield
            finally:
                await run_in_threadpool(runner.__exit__, None, None, None)
        finally:
            await run_in_threadpool(engine.dispose)

    app = FastAPI(
        title="AgentProof API",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        redirect_slashes=False,
    )
    api = APIRouter(prefix="/v1")

    @app.middleware("http")
    async def protect(
        request: Request, next_call: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        host_headers = request.headers.getlist("host")
        try:
            host = urlsplit(f"//{host_headers[0]}") if len(host_headers) == 1 else None
            if (
                host is None
                or host.hostname not in _LOOPBACK
                or host.username
                or host.path
                or host.query
                or host.fragment
                or host.port == 0
            ):
                return _error(400, "invalid_input", "Use a loopback host.")
        except ValueError:
            return _error(400, "invalid_input", "Use a loopback host.")
        if request.url.path == "/v1" or request.url.path.startswith("/v1/"):
            origins = request.headers.getlist("origin")
            if origins and origins != [f"http://{host_headers[0]}"]:
                return _error(403, "unauthorized", "Cross-origin request denied.")
            supplied = request.headers.getlist("authorization")
            if len(supplied) != 1 or not compare_digest(supplied[0].encode("latin-1"), expected):
                return _error(401, "unauthorized", "An owner bearer is required.")
        try:
            response = await next_call(request)
        except Exception:
            response = _error(500, "internal_error", "The local request could not be completed.")
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(AgentProofError)
    async def project_error(request: Request, error: AgentProofError) -> JSONResponse:
        if isinstance(error, ReportUnavailable):
            return _error(409, error.code, "No portable failure report is available for this run.")
        if isinstance(error, DecisionUnavailable):
            return _error(409, error.code, "No verified decision is available for this run.")
        if isinstance(error, BodyTooLarge):
            return _error(413, error.code, "The portable report exceeds the request limit.")
        for kind, (status, message) in _ERRORS.items():
            if isinstance(error, kind):
                return _error(status, error.code, message)
        return _error(500, "internal_error", "The local request could not be completed.")

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
        return _error(422, "invalid_input", "Request inputs failed validation.")

    @app.get("/healthz")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz")
    def ready() -> dict[str, str]:
        if not runner.ready:
            raise StorageUnavailable("Runner unavailable")
        return {"status": "ready"}

    @api.get("/catalog")
    def catalog() -> Catalog:
        return get_catalog(engine)

    @api.get("/dashboard/fixtures")
    def dashboard_fixtures() -> PackagedFixtures:
        return packaged_fixtures(engine, registry)

    @api.get("/dashboard/runs")
    def dashboard_runs(
        limit: Annotated[int, Query(ge=1, le=25)] = 5,
        cursor: Annotated[str | None, Query(max_length=512)] = None,
        totals: bool = True,
    ) -> DashboardPage:
        page = runner.history(limit, _before(cursor), totals, dashboard_run)
        anchor = page.items[-1] if page.more else None
        counts = page.verdicts
        return DashboardPage(
            items=page.items,
            next_cursor=f"{anchor.created_at.isoformat()}|{anchor.id}" if anchor else None,
            total=page.total,
            verdicts=None
            if counts is None
            else {
                "pass": counts["pass"],
                "block": counts["block"],
                "incomplete": counts["incomplete"],
                "undecided": counts["undecided"],
            },
        )

    @api.get("/dashboard/runs/{run_id}")
    def dashboard_detail(run_id: UUID) -> DashboardRun:
        return dashboard_run(runner.get(run_id))

    @api.get("/suites/{revision_id}")
    def get_suite(revision_id: UUID) -> SuiteRevision:
        return registry.get_suite(revision_id).spec

    @api.get("/policies/{revision_id}")
    def get_policy(revision_id: UUID) -> PolicyRevision:
        return registry.get_policy(revision_id).spec

    @api.post("/agents", status_code=201, response_model_exclude_none=True)
    async def register_agent(request: Request) -> RevisionRef:
        spec = await _body(request, AgentSpec)
        record = await run_in_threadpool(registry.register_agent, spec)
        return RevisionRef(id=record.id, key=record.key)

    @api.post("/agents/{agent_id}/versions", status_code=201)
    async def register_version(agent_id: UUID, request: Request) -> RevisionRef:
        spec = await _body(request, AgentVersionSpec)
        check_version(spec)
        agent = await run_in_threadpool(registry.get_agent, agent_id)
        record = await run_in_threadpool(registry.register_version, agent_id, spec)
        return RevisionRef(id=record.id, key=agent.key, revision=spec.version, digest=record.digest)

    def admit(spec: RunRequest) -> WireRun:
        existing = runner.find_request(spec)
        if existing is not None:
            return _summary(existing)
        return _summary(runner.submit(spec, manifest_for(engine, registry, spec)))

    @api.post("/runs", status_code=202)
    async def submit(request: Request, response: Response) -> WireRun:
        spec = await _body(request, RunRequest)
        record = await run_in_threadpool(admit, spec)
        response.status_code = 202 if record.state == "running" else 200
        response.headers["Location"] = f"/v1/runs/{record.id}"
        return record

    @api.get("/runs")
    def list_runs(
        limit: Annotated[int, Query(ge=1, le=100)] = 25,
        cursor: Annotated[str | None, Query(max_length=512)] = None,
    ) -> RunPage:
        rows = runner.list_runs(limit + 1, _before(cursor))
        items = [
            RunSummary(
                id=row.id,
                state=row.state,
                agent_version_id=row.agent_version_id,
                suite_revision_id=row.suite_revision_id,
                policy_revision_id=row.policy_revision_id,
                created_at=row.created_at,
                decision_status=row.decision_status,
            )
            for row in rows[:limit]
        ]
        anchor = items[-1] if len(rows) > limit else None
        return RunPage(
            items=items,
            next_cursor=f"{anchor.created_at.isoformat()}|{anchor.id}" if anchor else None,
        )

    @api.get("/runs/{run_id}")
    def get_run(run_id: UUID) -> WireRun:
        return _summary(runner.get(run_id))

    @api.get("/runs/{run_id}/decision")
    def get_decision(run_id: UUID) -> Decision:
        decision = runner.get(run_id).decision
        if decision is None:
            raise DecisionUnavailable
        return decision

    @api.get("/runs/{run_id}/events")
    def list_events(
        run_id: UUID,
        limit: Annotated[int, Query(ge=1, le=100)] = 25,
        cursor: Annotated[str | None, Query(max_length=512)] = None,
    ) -> EventPage:
        row = runner.get(run_id)
        resolve_fixture(row.manifest)
        events = row.trace.events if row.trace else []
        start = _offset(cursor, run_id, row.trace_digest)
        end = start + limit
        return EventPage(
            items=events[start:end],
            next_cursor=f"{run_id}|{row.trace_digest}|{end}" if end < len(events) else None,
        )

    @api.get("/runs/{run_id}/context")
    def get_context(run_id: UUID) -> RunContextView:
        row = runner.get(run_id)
        manifest = row.manifest
        resolve_fixture(manifest)
        sources = {fact.source_id: fact.excerpt for fact in manifest.suite.reference_facts}
        return RunContextView(
            agent=RevisionRef(
                id=row.agent_version_id,
                key=manifest.agent.key,
                revision=manifest.agent.version,
                digest=registry.get_version(row.agent_version_id).digest,
            ),
            suite=RevisionRef(
                id=row.suite_revision_id,
                key=manifest.suite.key,
                revision=manifest.suite.revision,
                digest=bytes_digest(manifest.suite.canonical_bytes()),
            ),
            policy=RevisionRef(
                id=row.policy_revision_id,
                key=manifest.policy.key,
                revision=manifest.policy.revision,
                digest=bytes_digest(manifest.policy.canonical_bytes()),
            ),
            config=manifest.agent.config,
            engine_version=manifest.engine_version,
            trace_schema_version=manifest.trace_schema_version,
            sources=[
                SourceRef(id=key, excerpt=excerpt) for key, excerpt in sorted(sources.items())
            ],
        )

    @api.get("/runs/{run_id}/report")
    def download_report(run_id: UUID) -> Response:
        row = runner.get(run_id)
        if (
            row.state != "finalized"
            or row.trace is None
            or row.decision is None
            or row.decision.status == "pass"
        ):
            raise ReportUnavailable
        raw_manifest = row.manifest.canonical_bytes()
        if raw_manifest not in (
            build_support_manifest("reference").canonical_bytes(),
            build_support_manifest("faulty").canonical_bytes(),
        ):
            raise ReportUnavailable
        return Response(
            build_report(row.manifest, row.trace, row.decision),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{run_id}.agentproof.json"'},
        )

    async def verify_report(request: Request) -> ReplayResult:
        if not replay_slot.acquire(blocking=False):
            raise RunnerBusy
        try:
            return await run_in_threadpool(
                replay_report, await _read_json(request, MAX_REPORT_BYTES)
            )
        finally:
            replay_slot.release()

    @api.post("/reports/replay")
    async def replay(request: Request) -> ReplayResult:
        return await verify_report(request)

    @api.post("/reports/inspect")
    async def inspect(request: Request) -> ReportInspection:
        return inspect_result(await verify_report(request))

    app.include_router(api)
    return app


def main() -> None:
    app = create_app(
        os.environ.get("AGENTPROOF_DATABASE_URL", "sqlite:///data/agentproof.sqlite3"),
        os.environ.get("AGENTPROOF_API_TOKEN", ""),
    )
    uvicorn.run(app, host="127.0.0.1", port=8000, workers=1, proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
