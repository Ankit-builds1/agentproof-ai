# AP-01 registry and migration

## Local commands

Use Python 3.12.13 and uv. The lockfile pins the application dependencies and development tools. These commands run from the checkout root and use the default local SQLite path unless the shell supplies `AGENTPROOF_DATABASE_URL`.

| Task | Command |
| --- | --- |
| Install | `uv sync --locked` |
| Initialize SQLite | `uv run --locked python -m alembic upgrade head` |
| Inspect revision | `uv run --locked python -m alembic current` |
| Compare schema with models | `uv run --locked python -m alembic check` |
| Test with coverage | `uv run --locked python -m pytest --cov=agentproof --cov-branch` |
| Lint and formatting | `uv run --locked python -m ruff check .` and `uv run --locked python -m ruff format --check .` |
| Type check | `uv run --locked python -m mypy src/agentproof` |

If Windows blocks uv while writing an entry-point executable, retry the locked sync with `--link-mode copy` and invoke the tools through `python -m`. Check the revision and the schema before opening repositories. A new file without the migration does not become a registry implicitly.

## Contracts and identity

- Use `AgentSpec` and `AgentVersionSpec` to register metadata and configuration. Registry methods return typed `AgentRef` or `StoredRevision` results.
- `SuiteRevision` stores ordered cases with typed task assertions and approved reference facts. `PolicyRevision` stores typed rules and a threshold. Reimporting the same revision is idempotent. Changing content requires a different revision identifier.
- `RunRequest`, `RunManifest` and `RecordedTrace` define inputs for later milestones. The manifest verifies policy case references and pins adapter, tool schema and engine revisions. Trace completeness and event semantics belong to the runner and evaluator.
- Decode wire JSON using `from_json`. The decoder rejects duplicate keys, floats and exponent notation even when the numeric value equals an integer, unsupported versions, invalid UTF-8 and integers outside the safe range. Config and trace facts reserve nesting space for the enclosing report. Use scaled integers or validated strings for decimal settings.
- SHA-256 covers RFC 8785 canonical bytes. Registry UUIDv5 values use logical identity in a fixed project namespace. They identify agents and revisions across databases. Digests identify content. Neither authenticates provenance.

## Persistence and checks

`create_sqlite_engine` enables foreign keys, a bounded busy timeout and WAL for file databases. The repository owns write transactions. It checks stored snapshot digests and suite ordering before returning revisions. SQLite constraints reject orphaned versions and invalid positions, and triggers reject in-place revision updates. Alembic owns the schema.

The [registry fixtures](../tests/fixtures/registry/support-suite.json) use synthetic data. Tests verify fresh and repeated upgrades, model/schema agreement, downgrade and re-upgrade on disposable databases, immutable duplicate handling, valid round trips and malformed inputs. CI runs these checks with the locked environment. The API, full evaluation suite, release gate and container smoke checks belong to later milestones.
