# AgentProof AI repository guidance

## Project and approvals

AgentProof AI evaluates trusted tool-using agents and produces reproducible release decisions for versioned suites, policies and traces. Begin Stage 3 only after explicit owner authorization.

Stay in this project directory. Obtain owner approval before consequential external actions, paid services, permission changes, significant merges, production releases or submission. Use synthetic or licensed data and trusted adapters. Keep private data, credentials, private reasoning and raw traces out of commits, logs and artifacts.

Keep Apache-2.0 for original work. Verify third-party permissions and record pinned dependencies, dataset provenance and model-weight terms before distribution. See [licensing](docs/licensing.md).

## Structure and conventions

- `docs/` holds requirements, architecture, API contracts and engineering plans.
- `codex-evidence/` holds verifiable evidence for the eight lifecycle stages.
- The intended implementation uses `src/agentproof/` for the Python core, SDK, CLI, API and persistence and `frontend/` for Next.js.
- Type public interfaces. Validate versioned inputs at boundaries. Keep gate semantics inside the shared Python domain. Preserve deterministic policies, reproducible replay and SQLite/PostgreSQL portability.
- Commit meaningful, coherent changes to feature or fix branches. Use Conventional Commits where practical and include verification, risks and evidence in PR descriptions. Request Codex review when it is enabled.

## Development checks

The planning checkout contains Markdown and design contracts. After the runtime is added, the intended commands are `uv sync --locked`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src/agentproof` and `uv run pytest`. Frontend checks will use the locked npm install, the project lint and typecheck scripts, and Playwright. Update this section when those entry points are runnable.

## Definition of done

Exercise the requested normal entry point and relevant failure paths. Inspect tool outputs before reporting results. Update docs and evidence with the commands, actual outcomes and acknowledged limitations. Record the active Codex model and effort when observable and request participant confirmation when unavailable. Link the real commit, PR and workflow artifacts when they exist.

## Code review rules

Prioritize incorrect gate decisions, incomplete-trace fail-open behavior, loss of immutable evidence, credential leaks, unauthorized writes and untrusted execution. Check database finalization for safe retries and duplicate submissions. Require concrete reproduction of a review finding.
