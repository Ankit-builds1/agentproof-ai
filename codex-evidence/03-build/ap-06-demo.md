# AP-06.3–06.5 combined demonstration

The participant confirmed GPT-6.3 Astra with High reasoning effort in the Codex UI for this sprint. The starting point was [PR #8's merge](https://github.com/Ankit-builds1/agentproof-ai/commit/d3c72b4fb4324971fb0a0cc2ea8db8dbf97f647a) after [post-merge CI](https://github.com/Ankit-builds1/agentproof-ai/actions/runs/50606081812).

## Reproduce the investigation

Follow the [local setup and walkthrough](../../docs/ap-06-foundation.md). For the [automated journey](https://github.com/Ankit-builds1/agentproof-ai/commit/3cfc1a3), install the locked Python and frontend dependencies, install Playwright Chromium and build Next.js. Run `npm run test:e2e -- -g "investigates"` from `frontend/`. The test starts a local FastAPI service with temporary SQLite storage and a production web server. It creates the two packaged runs and uses the actual API throughout.

1. [Trace Explorer](ap-06-3.md) opens each run and follows finding references.
2. [Comparison](ap-06-4.md) loads both recorded executions and links back to individual tool events.
3. [Reports](ap-06-5.md) exports, imports and verifies the failure, then replays the same bytes offline.

The six Chromium captures came from the full local browser run at 1440 × 990 and 390 × 844. IDs change on each run. Only synthetic records were used.

## Local verification and independent reviews

- From the repository root, `uv sync --locked`, Ruff lint and format checks, mypy and `uv run --locked python -m openapi_spec_validator docs/openapi.yaml` passed. `uv run --locked python -m pytest -q` passed 220 tests with two symlink privilege skips on Windows and a Starlette TestClient deprecation warning.
- In `frontend/`, type checking, 76 Vitest tests, the production build, npm audit and nine Playwright tests passed. A local scan of 230 build files found no synthetic owner token.
- Three parallel Codex agents implemented the authenticated read, Trace Explorer and comparison. The coordinating session implemented the shared transport, validation, reports UI, browser journey and integration. Separate independent agents reviewed workflow correctness and the safeguards for trace exposure, import and replay.
- Both reviews flagged inconsistent upstream results that could claim matching digests despite different decision fields. Review also found that the browser boundary could accept orphaned tool outcomes and invalid source or case references. Python already rejects these inputs. The proxy now compares the complete replayed decision with the verified upload. The [additional validation and regression tests](https://github.com/Ankit-builds1/agentproof-ai/commit/5a7c355) cover malformed projections. Both follow-up reviews reported no remaining blockers.

## Hosted verification

On [PR #9](https://github.com/Ankit-builds1/agentproof-ai/pull/9), all five [Quality jobs](https://github.com/Ankit-builds1/agentproof-ai/actions/runs/50787577141) passed for [9d92b6a](https://github.com/Ankit-builds1/agentproof-ai/commit/9d92b6a45e6ced17656c36cff5a15c09748c50b0). Linux ran 222 Python tests with 89% combined coverage. The Windows job ran 94 focused tests. Dashboard quality ran 76 Vitest tests and nine Chromium tests. Dependency audit and secret scan reported no findings. The [hosted Codex code review](https://github.com/Ankit-builds1/agentproof-ai/pull/9#issuecomment-7910195468) completed without findings for that commit. The separate security-focused review above was conducted locally.
