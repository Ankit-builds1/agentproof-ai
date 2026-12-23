# AgentProof AI

AgentProof AI evaluates tool-using agents and connects each release decision to the policy, dataset and recorded events that produced it. The local CLI compares two synthetic support-agent versions under the same release gate.

## Run the v1.0.0 candidate

From the repository root on a trusted computer with Docker Compose, run

```sh
docker compose up --build
```

Open [the dashboard](http://127.0.0.1:3000). A named volume keeps runs across restarts. The default Dockerfile target is the separate read-only demo. Use Compose for fixture execution and replay.

[Installation and release notes](docs/ap-08-release.md) · [Security boundaries](docs/deployment-strategy.md) · [Container verification and screenshots](codex-evidence/07-ship/ap-08.md)

The dashboard shows the application version. The tag and GitHub Release are pending. **Binary redistribution is blocked** while source and relinking obligations remain open.

[Launch checklist and proposed release](docs/launch/README.md) · [Render configuration](docs/launch/render.md) · [Third-party inventory and obligations](release/compliance/REDISTRIBUTION.md) · [Latest verification](codex-evidence/07-ship/launch.md)

## Run from source

[Install the dashboard and API](docs/ap-06-foundation.md#local-development) · [Troubleshooting](docs/ap-06-foundation.md#troubleshooting) · [Integration results and screenshots](codex-evidence/03-build/ap-06-6/README.md)

Run both packaged agents on the same suite and policy. The Reference run passes at 100%. Faulty scores 79.41% and is blocked. Open a failing check to see the recorded event, then download and replay the report. These results describe the packaged synthetic examples only.

The [read-only demo](https://agentproof-demo.onrender.com) is live. It serves fixed files with two recorded synthetic runs and has no server. See the [live verification report](docs/release/AGENTPROOF-LIVE-VERIFICATION.md). The professional licensing review is still missing, and no release is implied by the version number. See the [release checklist](docs/verification.md#release-readiness).

## CLI quickstart

AgentProof AI can export a blocked synthetic run and reproduce its full release decision offline. AP-02 supplies supervised synthetic execution and a SQLite-backed service for persistent redacted traces. [Release gate guide](docs/ap-03-release-gate.md) · [Portable report guide](docs/ap-04-portable-replay.md)

```text
uv sync --locked
uv run --locked agentproof run --fixture reference --json
uv run --locked agentproof run --fixture faulty --report-out failure.agentproof.json --json
uv run --locked agentproof replay failure.agentproof.json --json
```

The reference fixture exits 0. The faulty fixture exits 1 and returns findings linked to recorded events and reference sources. Replay returns the same blocking verdict and matching decision digests.

The local API provides durable run admission and stores decisions with their traces. Use the Python SDK to register versions, submit runs, page through evidence and download failure reports. [Local API and SDK guide](docs/ap-05-local-api.md)

The [local dashboard](docs/ap-06-foundation.md) shows verified release decisions and recent executions for one trusted local owner. Use **New run** to record the packaged Reference and Faulty fixtures in turn. Open **Runs** to investigate findings in Trace Explorer, compare recorded tool decisions, and [export and replay a portable report](docs/ap-06-foundation.md#investigating-a-release).

AgentProof AI's original code and documentation are licensed under [Apache-2.0](LICENSE). See the [licensing review](docs/licensing.md) for third-party components and assets.

- [Stage 1 brief](docs/understand.md)
- [Product requirements](docs/PRD.md)
- [Software requirements](docs/SRS.md)
- [Competitor analysis](docs/competitor-analysis.md)
- [Codex evidence pack](codex-evidence/README.md)
- [Stage 2 architecture review](docs/STAGE-2-REVIEW.md)
- [AP-02 runner and trace guide](docs/ap-02-trace-runner.md)

The initial implementation targets CPU-only local execution and synthetic fixtures. Findings describe the scenarios, policies and evidence used for that run.

## Regression and release checks

Run `uv run --locked python -m ci.reproduce` after installing the locked dependencies. It checks both fixture decisions, replays the failure and rejects a tampered copy. The [quality automation guide](docs/quality-automation.md) explains the full test suite, isolated CI replay and commit-specific JSON and Markdown reports.

## Local Python verification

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

The migration creates the ignored `data/agentproof.sqlite3` by default. Set `AGENTPROOF_DATABASE_URL` in your shell to use a different SQLite file. Use `uv run --locked python -m alembic current` to inspect its migration revision. The first migration covers agents, immutable agent versions, suite revisions, case order and policy revisions. The release gate CLI uses the built-in revisions directly. Replay reads the revisions embedded in the report.

For versioned JSON input, use the contract's `from_json` method. It checks the original JSON tokens, including decimals and duplicate keys, before Pydantic validation. Use the repository interfaces for writes so reads can verify the stored digests. The [AP-01 guide](docs/ap-01-registry.md) describes the entry points and local checks.
