# AgentProof AI

AgentProof AI is an open-source project in planning for evaluating tool-using AI agents. It is designed to connect a release decision to the policy, dataset and recorded events that produced it. The core demonstration will compare two controlled support-agent versions and reproduce a failed gate from a portable report without provider credentials.

## Project status

AP-02 adds supervised synthetic fixture execution and persistent, redacted traces to the Python registry. The tests and local runner use SQLite and require no provider credentials.

AgentProof AI's original code and documentation are licensed under [Apache-2.0](LICENSE). See the [licensing review](docs/licensing.md) for third-party components and assets.

- [Stage 1 brief](docs/understand.md)
- [Product requirements](docs/PRD.md)
- [Software requirements](docs/SRS.md)
- [Competitor analysis](docs/competitor-analysis.md)
- [Codex evidence pack](codex-evidence/README.md)
- [Stage 2 architecture review](docs/STAGE-2-REVIEW.md)
- [AP-02 runner and trace guide](docs/ap-02-trace-runner.md)

The initial implementation targets CPU-only local execution and synthetic fixtures. Findings describe the scenarios, policies and evidence used for that run.

## AP-01 local verification

Install uv and use the Python version in `.python-version`. From the checkout root:

```text
uv sync --locked
uv run --locked python -m alembic upgrade head
uv run --locked python -m alembic check
uv run --locked python -m pytest --cov=agentproof --cov-branch
uv run --locked python -m ruff check .
uv run --locked python -m ruff format --check .
uv run --locked python -m mypy src/agentproof
```

The migration creates the ignored `data/agentproof.sqlite3` by default. Set `AGENTPROOF_DATABASE_URL` in your shell to use a different SQLite file. Use `uv run --locked python -m alembic current` to inspect its migration revision. The first migration covers agents, immutable agent versions, suite revisions, case order and policy revisions. API serving, fixture execution and report replay are later milestones.

For versioned JSON input, use the contract's `from_json` method. It checks the original JSON tokens, including decimals and duplicate keys, before Pydantic validation. Use the repository interfaces for writes so reads can verify the stored digests. The [AP-01 guide](docs/ap-01-registry.md) describes the entry points and local checks.
