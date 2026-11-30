# AgentProof AI implementation backlog

**Execution gate** Owner approval of the Stage 2 design
**Critical path** Versioned inputs → projected traces → gate → export and replay → delivery surfaces → verified release

Use feature branches and small reviewed PRs. For each task below, add its acceptance check, run it to observe the gap, implement the scoped change, rerun targeted and adjacent checks, and commit the verified increment. Map issue IDs to these task IDs after the implementation plan is approved.

## P0 modules

| ID and planned branch | Files and work | Acceptance and dependencies |
| --- | --- | --- |
| AP-01 `feature/versioned-inputs` | `pyproject.toml`, lockfile, `domain/contracts.py`, `persistence/models.py`, `persistence/repositories.py`, Alembic and synthetic registry fixtures. Define `AgentSpec`, `AgentVersionSpec`, `RunRequest`, `RunManifest` and `RecordedTrace`. | Fresh and upgrade migration pass. Two versions and suite/policy revisions round-trip with stable digests. Duplicate conflicts fail and referenced revisions are immutable. Run repository migration and contract tests. |
| AP-02 `feature/trace-runner` | `domain/trace.py` and `runner/adapter.py`, `runner/tools.py`, `runner/fixtures.py`. Implement `AgentAdapter.invoke` and trusted `RunContext.call_tool`. | After AP-01, capture ordered and bounded events, prove a denied mock action causes no mutation, and redact synthetic sensitive fields before ingestion. Pin tests for clock, abort, invalid arguments and incomplete seals. |
| AP-03 `feature/release-gate` | `domain/policy.py`, `domain/evaluation.py`, and `cli/run.py`. Implement `evaluate(manifest, trace) -> Decision` with causal approval and scored grounding. | After AP-02, run both fixture versions against the same eight-case suite. Passing CLI exits 0 and faulty exits 1, with required findings linked to evidence. Missing critical observations and invalid causal order block. |
| AP-04 `feature/portable-replay` | `domain/bundle.py` and `cli/replay.py`, fixture acceptance metadata and `cli/regress.py`. Add export, `replay_report(raw) -> ReplayResult` and reviewed recorded-failure regression. | After AP-03, move a failed report to a clean process with no DB, network or provider configuration. Reproduce full decision and digest. Reject edited envelopes and unknown versions. A correctly rehashed incomplete report must never pass. Verify the preserved failure in CI. |
| AP-05 `feature/api-sdk` | `application/service.py`, `api/main.py`, API routes, `sdk/client.py` and packaged fixture entry points. | After AP-01 through AP-04, implement durable 202 admission, ownership-bound finalization and restart recovery. Verify same-key retries, ownership conflicts, SDK registration, context reads, trace pagination and report download. CLI and API produce identical decisions for identical input snapshots. |
| AP-06 `feature/run-dashboard` | `frontend/` routes for catalog, run detail and comparison, typed API client, trace timeline and Playwright. | After AP-05, compare the two fixture runs and navigate a failed rule to its event and source references. Display incomplete evidence distinctly and expose no client credential. Verify parity with API and CLI decisions. |
| AP-07 `feature/quality-automation` | `.github/workflows/quality.yml`, `gate.yml`, and doc/evidence validation entry points. | Start lint, types, test and scan checks with AP-01. Add gate after AP-03 and replay regression after AP-04. A failed evaluation prevents the deployment-dependent step and retains safe diagnostics. Verify standard runner configuration and publish actual PR checks. |
| AP-08 `feature/runnable-release` | Compose, Dockerfiles, startup migration, README usage, runbook, release prep workflow, regression and evidence skills and eight-stage evidence index. | After AP-06 and AP-07, run both fixtures and one offline report replay from a clean tagged checkout. Verify readiness, smoke, docs, coverage reports and owner approval boundary. Produce and verify a runnable release package. |

Paths under `domain/`, `runner/`, `persistence/`, `cli/`, `application/`, `api/` and `sdk/` are relative to `src/agentproof/`. Tests are grouped by layer under `tests/` and `frontend/` for component/browser coverage. The [verification strategy](verification.md) defines cross-module checks.

## Review focus

- AP-02 checks a case seal interrupted after an action attempt and confirms that available evidence is retained.
- AP-03 checks an approval bound to another action and a score above threshold with a critical violation.
- AP-04 checks a canonically valid, newly digested envelope with critical evidence removed. The result must be incomplete or replay mismatch.
- AP-05 checks identical requests during finalization and a restart with a reserved but uncommitted run.
- AP-06 checks a missing trace anchor and verifies the UI shows the recorded reason and maintains the blocking verdict.

## Planned verification checkpoints

| Task | First check to automate |
| --- | --- |
| AP-01 | In `tests/integration/test_revisions.py`, persist an initial version through a fresh migration, then assert stable digests and rejection of conflicting versions and non-replayable nested numeric config. |
| AP-02 | In `tests/unit/test_trace.py`, deny a mock action, assert that its projectable attempt and outcome are retained, and assert that synthetic private arguments never enter the snapshot. |
| AP-03 | In `tests/unit/test_gate.py`, combine a critical violation and a score at or above threshold, then assert `block`. Remove required evidence and assert `incomplete` with a null score. |
| AP-04 | In `tests/integration/test_replay_cli.py`, invoke the packaged CLI without credentials or a database, assert the expected exit 1 and equal normalized reasons, then check a corrupted digest returns exit 2. |
| AP-05 | In `tests/integration/test_run_api.py`, retry one request key in progress and after finalization, assert 202 then 200, and verify only one run is persisted. |
| AP-06 | In `frontend/tests/run-comparison.spec.ts`, read two fixture runs and navigate from a blocked finding to its event while the displayed decision matches the API response. |
| AP-07 | On a feature PR, assert a faulty-fixture exit 1 explicitly and verify a failed gate skips the deployment-dependent step while publishing permitted diagnostics. |
| AP-08 | From a fresh checkout, reproduce the demo with the release Compose file, verify readiness and replay the downloaded report offline. |

For each Python checkpoint, run `uv run pytest <test-file> -q` followed by the corresponding layer suite. For AP-06, run the Playwright suite through the project's frontend command. AP-07 and AP-08 require real workflow and smoke results in the evidence pack.

## P1 order and decision points

| Priority | Plan | Evidence required to proceed |
| --- | --- | --- |
| 1 | Scheduled fixture regression and reusable Codex workflows. | P0 regression CLI is stable. Demonstrate scheduled/manual runs using real workflow records. |
| 2 | Structured LLM evaluators with validated outputs and a provider abstraction. Begin with a mock, pinned rubric and labelled holdout. | Measure agreement and abstention. Real calls require access and cost approval. |
| 3 | Source-linked RAG with embeddings, CPU-based local retrieval and Transformer NLI. | Measure retrieval recall and evidence labels against deterministic grounding. Add Qdrant only if filtering, scale or retrieval measurements justify a service. |
| 4 | LangGraph-based multi-agent evaluation for genuinely distinct tasks with typed state, concurrent independent checks, budgets and structured failure outcomes. | Compare to sequential evaluators and prove P0 gate parity. |
| 5 | Model and reasoning-effort comparison plus an interactive execution graph. | Supported settings, repeated trials and observable measurements. Wire graph nodes to real event IDs and preserve the accessible trace view. |
| 6 | Execution anomaly detection and Z3 constrained trace checks. | Compare to interpretable rules using held-out cases. Use Z3 only for a bounded property with a clear advantage over direct checks and publish the exact modeled assumptions. |

Target a first local gate by 9 December and replay and API by 15 December. Aim for a working dashboard and a clean Compose release candidate by 19 December. Advance to P1 during 20–23 December only after the P0 acceptance checks pass, including smoke and replay from a clean candidate. Time-box the scheduled regression workflow and structured evaluator prototype first. Reserve 24–26 December for the final release, documentation and evidence. If P0 slips, defer optional work. The internal readiness target is 27 December.
