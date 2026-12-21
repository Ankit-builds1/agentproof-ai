# HTTP, SDK and CLI contracts

## HTTP API

The [OpenAPI contract](openapi.yaml) defines the v1 release surface. All request and response bodies use JSON. Use the configured owner bearer on every `/v1` route. Next.js proxies protected reads and confirmed packaged fixture submissions with a server-side credential. A summary's `decision_status` mirrors the stored decision status or is null if no decision exists.

| Route | Contract |
| --- | --- |
| `GET /healthz`, `GET /readyz` | Liveness reports process health. Readiness checks whether the local service is open and healthy after startup. A busy slot can still reject a new run. Neither check authenticates the owner. |
| `POST /v1/agents`, `POST /v1/agents/{agent_id}/versions` | Register metadata and an immutable revision. Reject duplicate keys and differing versions with 409. Adapters must already exist in the trusted registry. |
| `GET /v1/catalog` | List known agent versions, suite revisions and policy revisions. Built-in P0 revisions load from checked-in fixtures or an owner-supplied validated local file at startup. |
| `GET /v1/dashboard/fixtures` | Return the three immutable revision IDs for each packaged profile after checking the registered manifest against the package. Combine one set with a fresh request key for the existing run submission API. |
| `GET /v1/dashboard/runs` | Read a compact newest-first page and global execution count in one SQLite snapshot. The opaque cursor uses creation time and ID. The default page size is 5 and the maximum is 25. |
| `GET /v1/dashboard/runs/{run_id}` | Poll one compact run. Includes creation and finish timestamps, pinned agent, suite and policy labels, state, verified verdict and score in basis points. A missing decision or incomplete result has no score. |
| `GET /v1/suites/{revision_id}`, `GET /v1/policies/{revision_id}` | Read a pinned suite or policy snapshot by immutable revision UUID. |
| `POST /v1/runs` | Reserve a bounded local run from immutable revision UUIDs. Return 202 with `Location` for an accepted request or an in-progress duplicate, 200 for a terminal duplicate, 409 for conflicting key reuse, and 503 for runner or storage unavailability. GET the location for the terminal result and decision. |
| `GET /v1/runs`, `GET /v1/runs/{run_id}` | Cursor-based summaries sorted by creation and ID, plus a detailed run with the decision and evidence references. A run in progress has no decision. |
| `GET /v1/runs/{run_id}/context` | Bounded, projected agent configuration, pinned manifest revisions and stable source IDs with approved excerpts. Clients link findings to those excerpts and show the diagnostic for missing evidence. |
| `GET /v1/runs/{run_id}/events` | Cursor-page the redacted trace in stable case order and sequence. |
| `GET /v1/runs/{run_id}/decision` | Read the persisted verdict, score, findings and evidence references. Returns 409 when no decision exists. |
| `GET /v1/runs/{run_id}/report` | Download a finalized block or incomplete result as a portable JSON report, including available evidence. Reject export for non-finalized runs or findings that cannot be exported safely. |
| `POST /v1/reports/replay`, `POST /v1/reports/inspect` | Import one portable report for offline validation and recomputation. Replay returns the full decision and comparison digests. Inspect returns verified metadata. The endpoints do not write a run or launch a fixture. |

The error envelope contains `code`, a safe human-readable `message` and a server-generated `request_id`. Stable codes include `invalid_input`, `unauthorized`, `not_found`, `request_conflict`, `runner_busy`, `report_unavailable` and `storage_unavailable`. Do not include raw request bodies or traceback excerpts. A blocked evaluation returns a successful HTTP run resource with a blocking decision. Reserve 4xx and 5xx for transport and service errors.

### Dashboard investigation

| Browser route | Protected local API | Behavior |
|---|---|---|
| `GET /api/runs/{id}/evidence` | `GET /v1/dashboard/runs/{run_id}/evidence` | Return a verified snapshot with the run, projected events, decision, original trace and decision digests, pinned excerpts and export eligibility. |
| `GET /api/runs/{id}/report` | `GET /v1/runs/{run_id}/report` | Send exact AP-04 bytes with a UUID-based attachment name. |
| `POST /api/reports/inspect` | `POST /v1/reports/inspect` | After successful Python verification, show embedded pins, seal, event count and original decision. |
| `POST /api/reports/replay` | `POST /v1/reports/replay` | Return the reproduced decision and compare original and reproduced digests. |

The evidence read adds the seal and canonical decision digest absent from paginated event reads. A null seal denotes unavailable evidence, false denotes an unsealed prefix and true denotes a sealed trace. The trace digest belongs to the original snapshot. The projection omits answer claims. Missing finding references produce HTTP 503 `missing_evidence_reference`. Corrupt stored snapshots also fail closed. Comparison uses two independent reads and has no write API.

Finding links must resolve against the same pinned suite and recorded trace. A missing case, event or source makes affected API reads return HTTP 503, including summary pages that verify the damaged record for their totals. Clients must withhold the result until a verified read succeeds.

### Dashboard totals

The dashboard page returns the exact number of executions in `total`, independent of page size and cursor. For up to 200 runs the service verifies stored manifests, traces and decision records before counting all verdicts in the same snapshot. A missing decision counts as `undecided`, including running, abandoned and execution-error records. An explicit incomplete decision counts as `incomplete`. Integrity failures abort the affected read with a service error.

For more than 200 runs, or when the caller requests `totals=false`, the service checks only the displayed records and returns `verdicts: null`. This bounds the cost of evidence verification. Clients must show unavailable verdict totals in that case. Each subsequent page uses a fresh snapshot. The browser receives no configuration, events, request keys or decision payloads from these routes.

## Python SDK

The first public API wraps typed metadata and trusted adapter execution.

- `AgentProofClient(base_url: str, token: str, *, timeout_seconds: float = 70.0)` accepts the owner-configured local API base and credential. Registration methods are `register_agent(spec: AgentSpec) -> AgentRef` and `register_version(agent_id: UUID, spec: AgentVersionSpec) -> AgentVersionRef`.
- `start_run(request: RunRequest) -> RunRecord`, `get_run(run_id: UUID) -> RunRecord`, `get_context(run_id: UUID) -> RunContextView`, `list_events(run_id: UUID, *, cursor: str | None = None) -> EventPage` and `download_report(run_id: UUID) -> bytes` retain typed API semantics.
- `AgentAdapter` provides `invoke(case: Scenario, context: RunContext) -> AgentOutput`. `RunContext.call_tool(tool_id: str, arguments: dict[str, JsonValue]) -> ToolOutcome` is the trusted path for fixture tools. The wrapper handles event recording and policy checks. The caller owns the adapter's storage and safe execution environment.
- `evaluate(manifest: RunManifest, trace: RecordedTrace) -> Decision` and `replay_report(raw: bytes) -> ReplayResult` are pure domain entry points. Limits, versions and approved inputs come from validated contracts.

The client distinguishes transport errors, API errors and evaluated blocks. It retries safe reads within a capped budget and retries submissions only with the original request key. `start_run` returns the current record without polling. Callers may poll the run location within the configured client deadline. A 503 can occur before reservation or after an ambiguous commit. Retry with the same key after the service is ready. Adapter examples use synthetic identifiers and mock tools.

Validate the entire adapter config against the same v1 value profile at SDK and HTTP registration and during replay. Reject decimals, exponent-form numeric tokens, out-of-range integers and duplicate object keys before storing an immutable version. Return 422 with `invalid_input` for registration violations. Decimal settings use an adapter-defined fixed-scale integer or a validated decimal string with a documented unit. [Replay profile](failure-report.md)

## CLI

| Command | Purpose |
| --- | --- |
| `agentproof run --fixture reference --json` | Run the baked-in suite in the local fixture process and return the canonical decision. `faulty` selects the companion fixture. |
| `agentproof run --fixture faulty --report-out failure.agentproof.json --json` | Evaluate the local fixture and export a portable report for a block or incomplete decision. |
| `agentproof inspect failure.agentproof.json --json` | Verify and summarize the report without printing embedded evidence. |
| `agentproof replay failure.agentproof.json --json` | Validate the bundle and reproduce the full original gate offline. The result includes the decision and both decision digests. |
| `agentproof export --run <uuid> --out failure.agentproof.json` | Verify and atomically save a portable report from the local API. |
| `agentproof regress <approved-fixture-directory> --json` | Check a reviewed set of pinned reports and expected findings. |

Exit 0 means a passing run for `run` or matching expectations for `regress`. Exit 1 means an evaluated block or incomplete result for `run`, the reproduced blocking result for `replay`, or a changed expectation for `regress`. Exit 2 means invalid input, unsupported bundle/evaluator version, replay mismatch or execution errors. A matched replay of a passing decision would exit 0, though P0 exports only block and incomplete bundles. Successful export exits 0. Machine output goes to stdout and diagnostics to stderr.
