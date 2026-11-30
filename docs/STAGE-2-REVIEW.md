# AgentProof AI Stage 2 architecture review

**Status** Reviewed design awaiting owner authorization for Stage 3

**Scope** CPU-only local demonstration and reproducible public development evidence

## Project vision and scope

AgentProof AI helps developers decide whether a change to a tool-using agent should ship. It connects the release decision to immutable agent, suite and policy revisions and to the exact observable events that support each finding. The reference user runs two versions of a support agent, compares their results and replays a previously blocked run on a different machine without provider credentials.

| Priority | Deliverable |
| --- | --- |
| P0 | Versioned registry, local SDK and API, supervised trusted fixtures, redacted traces, deterministic task, grounding and policy checks, scorecards and a trace dashboard, portable reports, offline replay, recorded-failure regression, CI gate, tests and an installable release. |
| P1 | Structured LLM evaluation, LangGraph multi-agent orchestration, source-linked RAG and embeddings, Transformer NLI and deep learning grounding, model and reasoning-effort benchmarks, anomaly detection, interactive execution graphs, scheduled regressions and bounded Z3 verification where it improves assurance. |
| P2 | Distributed execution, additional agent frameworks, broader formal verification and governance, multi-tenancy and advanced anomaly detection. |

P0 preserves a versioned evidence view and typed evaluator findings so advisory P1 signals can be added without changing the offline evaluator. Qdrant is a candidate if measured corpus size, metadata filtering or retrieval latency justifies another service.

## Final proposed architecture

```mermaid
flowchart LR
    SDK[Python SDK] --> API[Loopback FastAPI]
    Browser[Local browser] --> UI[Next.js read-only proxy]
    UI --> API
    API --> Store[(SQLite and Alembic)]
    API --> Supervisor[Trusted fixture supervisor]
    Supervisor --> Trace[Projected recorded events]
    CLI[Local CLI and CI] --> Supervisor
    Trace --> Core[Shared evaluation and policy core]
    Core --> Decision[Canonical gate decision]
    Decision --> API
    Core --> Bundle[Portable JSON report]
    Bundle --> Replay[Offline replay and regression]
    Replay --> Core
    Trace -. approved evidence view .-> Advisory[Optional P1 evaluators]
```

### HLD and LLD

FastAPI reserves one durable run and returns HTTP 202. A lifespan-owned supervisor runs a trusted, synthetic adapter subprocess with a hard parent deadline and bounded JSON event stream. The recorder captures only approved, observable facts. The same Python domain evaluates CLI, API and CI inputs. The UI reads the persisted decision and never computes its own verdict. One same-host process owns the SQLite volume. A transaction conditions completion and slot release on the same reservation token. On ambiguous persistence, reread the authoritative record and stop accepting work if ownership cannot be safely resolved.

The domain holds typed contracts, trace validation, policy evaluation, aggregation and report decoding. Runner, persistence and transport depend on these contracts. P1 retrieval, model providers and orchestration consume evidence through a versioned interface. Keep OpenTelemetry export optional. Map run, case and event IDs and supported latency metadata to spans. Exclude raw payloads. Python 3.12 and Node 24 are the planned baseline. Pin `uv.lock`, the npm lockfile and container image digests during implementation. [HLD](HLD.md) · [LLD](LLD.md) · [OpenTelemetry GenAI conventions](https://github.com/open-telemetry/semantic-conventions-genai)

### Database

```mermaid
erDiagram
    AGENT ||--o{ AGENT_VERSION : has
    AGENT_VERSION ||--o{ EVAL_RUN : evaluates
    SUITE_REVISION ||--|{ SCENARIO : contains
    SUITE_REVISION ||--o{ EVAL_RUN : inputs
    POLICY_REVISION ||--o{ EVAL_RUN : applies
    EVAL_RUN ||--o{ TRACE_EVENT : records
    EVAL_RUN ||--o{ FINDING : produces
    EVAL_RUN ||--o| RUN_DECISION : finalizes
    EVAL_RUN |o--o| RUN_SLOT : reserves
```

The run stores the exact manifest and digest, including pinned adapter and tool schema revisions. Trace events use the case ID and sequence as evidence references. Findings reference observed events and approved sources. Keep the slot, run and terminal decision consistent in the same database. SQLite uses foreign keys, local WAL and Alembic migrations. Test repository contracts before any PostgreSQL move. [Schema and migration plan](database-schema.md)

### API and SDK

The bearer-protected API registers metadata and versions and serves the fixture catalog, run summaries, redacted events, projected configuration and source excerpts, and failure reports. Health routes have no sensitive response data. `POST /v1/runs` accepts immutable revisions and a caller UUID. Matching retries reuse the record, conflicting retries return 409 and service unavailability returns 503. SDK methods wrap registration, start, polling, events, context and report download. The trusted adapter calls simulated tools through an instrumented wrapper. [HTTP and SDK](interfaces.md) · [OpenAPI](openapi.yaml)

## Evaluation, report and replay

The recorder validates policy inputs at the tool boundary. The evaluator validates the recorder seal and event continuity, checks expected terminal outcomes and recalculates tool authorization. A missing observation produces an incomplete decision. An unexpected timeout, inconsistent authorization or other critical rule failure blocks a complete run even when its score clears the threshold. Decisions include stable findings and evidence references.

A v1 failure report is a bounded JSON envelope containing the exact redacted manifest and trace, the expected decision and canonical SHA-256 digests. Limits cover the file, canonical sections, case and event counts and parser depth. An offline parser checks the schema and hashes, selects a pinned local evaluator and compares the full recomputed decision. Digests detect disagreement or corruption and do not authenticate authorship. Recorded regressions pin the original artifact and expected findings and check both historical replay and the current evaluator. [Evaluation and policy](evaluation-policy.md) · [Report and replay](failure-report.md)

## Security boundaries

The local browser is trusted within the owner's loopback environment. Next.js forwards allowlisted read routes and keeps its API credential server-side. The API accepts only registered, trusted fixtures. Worker subprocesses bound execution time and memory inputs for this trust model. Public hosting of arbitrary agents requires separate isolation, authorization and quotas. Replay interprets report data without opening embedded paths or URLs. The database, exported reports and logs exclude raw prompts, credentials, private reasoning and unapproved external data. [Security architecture](security-architecture.md)

## Advanced AI integration

Start with a structured LLM rubric and a mock provider to establish a typed result, abstention behavior and a held-out comparison. Add source-linked retrieval and an embedding baseline, then measure Transformer NLI against curated textual entailment labels. Use LangGraph to coordinate only independent evaluation tasks with shared budgets, typed state and reproducible failure handling. Compare model and reasoning-effort settings on fixed cases, with measured cost and uncertainty. Evaluate anomaly detectors against simple rules before adding an ML model. Use stable event IDs for the interactive execution graph. Pursue Z3 only for a bounded property with a clear advantage over direct checks. [P1 decision criteria](implementation-backlog.md)

## Testing, automation and acceptance

| Area | Required result |
| --- | --- |
| Registry and storage | Clean and upgrade migrations pass. Revisions are immutable, overlapping service startup is rejected, and request retries and fault recovery preserve one authoritative run. |
| Trace and gate | Same suite and policy produce a complete passing reference and a complete blocked faulty version. A separate missing-evidence fixture is incomplete. Malformed input returns exit 2. Each critical finding points to a valid event or explains the missing observation. |
| Portable reports and regression | Offline replay reproduces status, score, findings and digests. Corrupt or unsupported inputs fail closed. CI checks the current evaluator against reviewed recorded failures. |
| Dashboard and SDK | Run details, comparisons and approved source excerpts match the API. The browser receives no bearer token. |
| CI and release | Lint, typing, secret and dependency checks, tests, link/contract checks and fixture validation run in PR CI. The failing control receives its expected status and diagnostics. Release smoke and the passing gate attest the exact candidate commit and images. |

Use pytest for unit, contract, persistence and CLI tests and Playwright for the dashboard. Test the fixture pair three times with fixed inputs and report actual detection rates, replay matches, latency and limitations. Automate evidence indexing from real commit and run links. Schedule deterministic regressions after the suite is stable. Add Codex skills for verifiable workflows and request Codex PR review when enabled. Build Docker images, prepare release materials and verify clean startup before the owner approves publication. [Testing and benchmark methods](verification.md) · [Deployment and automation](deployment-automation.md)

## Differentiation, costs and risks

Promptfoo can check trace spans and act in CI. LangSmith and LangGraph support trace-based regression and checkpoint replay. OPA can log policy inputs and bundle revisions. AgentProof's hypothesis is that one redacted, portable report can explain and reproduce a release decision without the original database or model credentials. Run the same synthetic scenario against these tools before claiming a material advantage. [Competitor matrix](competitor-analysis.md)

Plan for 2 vCPU and 4 GB RAM and an eight-case run within 60 seconds. These are targets. The required demo uses standard public GitHub Actions runners and local Docker Compose for ₹0 in incremental API and hosting charges. Optional paid evaluator budget is approximately $0.54 for 120 calls at illustrative rates of $1 per million input tokens and $5 per million output tokens, assuming 2,000 input and 500 output tokens per call. Provider choice, current rates, retries and billing limits require a separate approval. [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)

Risks include incorrect trace completeness, trusted subprocess portability, SQLite recovery, false confidence in synthetic benchmark results, dependency redistribution and optional features competing with release readiness. Apache-2.0 applies to project-authored material. Exact third-party artifacts need a release inventory. [Risk register](risk-register.md) · [Licensing](licensing.md)

## Independent review dispositions

| Finding | Design change |
| --- | --- |
| A timed-out case could pass on unrelated checks. | Require an expected terminal outcome and a case assertion. Treat unexpected terminal status as critical. |
| Tool traces could report a decision and outcome that disagree. | Recompute authorization from pinned facts and require an allowed outcome combination. |
| A stalled worker or overlapping startup could corrupt slot recovery. | Supervise a bounded child, lock the local volume and condition finalization on ownership. |
| API admission, transport retries and terminal states were ambiguous. | Persist before 202, poll a run location, and define terminal retries and error recovery. |
| Stored metadata and capture limits did not guarantee an exportable snapshot. | Persist the canonical manifest, reserve capture budget and verify digests and file size at export. |
| CI exit 1 hid the difference between block and incomplete. | Assert JSON outcomes and findings on separate complete, incomplete and malformed fixtures. Verify the release against exact candidate digests. |
| API evidence references lacked source context. | Add a redacted run context endpoint with pinned revisions and approved excerpts. |
| Replay across versions needed a retained baseline. | Pin the historical artifact and independently compare the current evaluator with the same expected findings. |
| Codex found that registration could admit decimal config which offline replay rejects. | Share a recursively enforced v1 value profile across registration, capture, export and replay. Use scaled integers or validated strings for decimal parameters. [Codex finding](https://github.com/Ankit-builds1/agentproof-ai/pull/1#discussion_r4739064594) |

These changes specify behavior and tests. Runtime verification belongs to Stage 3 and later milestones.

## Stage 3 sequence

Begin, after authorization, with AP-01 versioned contracts, SQLite repositories and migration tests. Then add the trusted runner, release gate, report and offline replay, API and SDK, dashboard, and release candidate. Introduce CI with the first testable increment. Work proceeds as each milestone passes review. Preserve P0 readiness before optional work and use remaining time for P1, benchmarks and verification. The internal submission readiness target remains 27 December 2026. The exact organizer cutoff is unverified. [Detailed backlog](implementation-backlog.md)
