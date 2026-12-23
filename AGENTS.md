# AgentProof AI repository guidance

## Project and approvals

AgentProof AI evaluates trusted tool-using agents and produces reproducible release decisions for versioned suites, policies and traces. Follow the latest owner-approved implementation milestone. Obtain owner approval before merging a feature PR.

Stay in this project directory. Obtain owner approval before consequential external actions, paid services, permission changes, significant merges, production releases or submission. Use synthetic or licensed data and trusted adapters. Keep private data, credentials, private reasoning and raw traces out of commits, logs and artifacts.

Keep Apache-2.0 for original work. Verify third-party permissions and record pinned dependencies, dataset provenance and model-weight terms before distribution. See [licensing](docs/licensing.md).

## Structure and conventions

- `docs/` holds requirements, architecture, API contracts and engineering plans.
- `codex-evidence/` holds verifiable evidence for the eight lifecycle stages.
- The intended implementation uses `src/agentproof/` for the Python core, SDK, CLI, API and persistence and `frontend/` for Next.js.
- Type public interfaces. Validate versioned inputs at boundaries. Keep gate semantics inside the shared Python domain. Preserve deterministic policies, reproducible replay and SQLite/PostgreSQL portability.
- Commit meaningful, coherent changes to feature or fix branches. Use Conventional Commits where practical and include verification, risks and evidence in PR descriptions. Request Codex review when it is enabled.

## Development checks

Use `uv sync --locked`, `uv run --locked python -m ruff check .`, `uv run --locked python -m ruff format --check .`, `uv run --locked python -m mypy src/agentproof` and `uv run --locked python -m pytest`. Use Alembic to initialize and check the schema. Exercise downgrade paths only on disposable test databases. [AP-01 guide](docs/ap-01-registry.md)

AP-02 runs only the checked-in synthetic fixture registry. Use the local service's ownership context for any run that writes to SQLite. Treat timeout, cancellation, interrupted state, unsealed evidence and storage errors as nonpassing inputs for later release gates. [AP-02 guide](docs/ap-02-trace-runner.md)

AP-03 exposes the same pure evaluator to the reference and faulty CLI profiles. Run both profiles when changing the suite, policy, trace contract or gate. [AP-03 guide](docs/ap-03-release-gate.md)

For dashboard changes, use the [dashboard verification commands](docs/ap-06-foundation.md#verification-and-production-build) from `frontend/`. Build before Playwright. Keep ports 3210 and 8210 free for its disposable services. Review captures for synthetic data only before adding evidence.

The "Static files match source" check rebuilds the public demo and compares it with [the approved hashes](release/static/SHA256SUMS) and the `demo-site` branch. A dashboard change fails it until the owner approves new site files. Never update the hashes or `demo-site` only to make it pass. [Static demo guide](docs/release/static-demo.md)

For automation changes, run `uv run --locked python -m pytest tests/unit/test_quality_automation.py` and `uv run --locked python -m ci.reproduce`. Check the five producer jobs and the [quality report](docs/quality-automation.md) for the same source and tested commits. Keep decision pins under review.

## Definition of done

Exercise the requested normal entry point and relevant failure paths. Inspect tool outputs before reporting results. Update docs and evidence with the commands, actual outcomes and acknowledged limitations. Record the active Codex model and effort when observable and request participant confirmation when unavailable. Link the real commit, PR and workflow artifacts when they exist.

## Code review rules

Prioritize incorrect gate decisions, incomplete-trace fail-open behavior, loss of immutable evidence, credential leaks, unauthorized writes and untrusted execution. Check database finalization for safe retries and duplicate submissions. Require concrete reproduction of a review finding.
