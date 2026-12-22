# AP-07 quality automation

The [Quality workflow](../.github/workflows/quality.yml) runs on pull requests and pushes to main. It also accepts manual dispatch once installed on the default branch. Five jobs produce evidence. **Quality report** reads their results without rerunning tests or receiving credentials. All jobs use read-only repository access. Actions are pinned by commit and checkout credentials are discarded.

## What runs

| Check | Evidence and failure conditions |
| --- | --- |
| Python quality | Python 3.12.13, uv 0.11.12, lock check, wheel build, Ruff, strict mypy, OpenAPI validation, disposable SQLite migration, live CLI controls and branch coverage. Pytest covers registry, runner, traces, evaluator, API, SDK, replay and automation. The contract tests compare the documented HTTP operations with FastAPI and check real decision, dashboard evidence, replay and inspection responses. |
| Windows fixture lifecycle | The existing targeted subprocess, CLI, trace, migration and service tests run on Windows. These overlap the Linux suite by design. Never add the two counts together as distinct cases. |
| Dashboard quality | Node 24.14.0, locked install, explicit npm audit at high severity, type check, Vitest, Next.js production build and Chromium against a disposable local API. Playwright verifies both submissions, comparison, replay and unchanged history. |
| Dependency audit | Export the locked Python runtime and development groups with hashes. Run strict pip-audit with dependency resolution disabled. The audit checks the runner's applicable environment. |
| Secret scan | Verify the pinned Gitleaks binary checksum, scan full checkout history and redact matches. No scanner output is copied into the quality report. |

The pull request number scopes cancellation to older runs on the same PR. Main and dispatch runs use distinct run IDs. Test deadlines are shorter than the job deadlines. No workflow automatically approves upgrades, merges, changes protection or publishes a release. Review dependency and lockfile diffs together. The separate [container workflow](../.github/workflows/containers.yml) tests and scans both runtime images. Its results are independent of the five-job quality summary.

## Local regression

Use a Git checkout with uv and Node installed. From the root, run the following commands.

```sh
uv lock --check
uv sync --locked
uv build --wheel --out-dir .artifacts/wheels
uv run --locked python -m ruff check .
uv run --locked python -m ruff format --check .
uv run --locked python -m mypy src/agentproof ci
uv run --locked python -m openapi_spec_validator docs/openapi.yaml
uv run --locked python -m ci.reproduce
uv run --locked python -m pytest --cov=agentproof --cov-branch
```

For a quick check, run `uv run --locked python -m pytest tests/unit/test_quality_automation.py`. Follow the [dashboard build and test guide](ap-06-foundation.md#verification-and-production-build) in a second terminal. Use an empty SQLite database for [migration checks](ap-01-registry.md).

[Reproduction](../ci/reproduce.py) runs the installed CLI in a temporary directory with a restricted environment. It checks exit codes, canonical output and the full [reviewed decisions](../ci/controls.py), including ordered findings and references. Reference must pass at 10,000 basis points. Faulty must block at 7,941 with seven non-passing findings. The harness verifies the exported failure, compares the full decision and both digests, edits the score and requires rejection, then checks the pinned historical regression. The installed CLI tests additionally compare two executions of each profile byte for byte.

Local reproduction reports `isolated: false`. On the hosted Linux runner, `--isolate` uses a separate network namespace for replay and regression, checks that only loopback is present, and runs the CLI under the runner's own UID. A local run without isolation cannot satisfy that CI requirement. If a reviewed fixture or policy changes, inspect its manifest, trace, ordered findings and score before updating pins. Never regenerate them automatically on a failing PR.

## Report contract

The job summary and `quality.md` render the same data as `quality.json`. The files are retained for 14 days in `quality-<tested_sha>-<run_id>-<attempt>`. Sanitized Python JUnit and coverage XML totals are retained separately for seven days in `python-quality-<run_id>-<attempt>`. Artifacts use explicit file paths. Raw traces, report payloads, command output, original case names and failure messages stay out of uploads.

| JSON field | Meaning in schema version 1 |
| --- | --- |
| `source_sha`, `tested_sha` | PR head and actual checkout respectively. GitHub normally tests a proposed merge for a PR. The report verifies the checkout against the workflow SHA. Main pushes use the same SHA for both fields. |
| `run_id`, `attempt` | Decimal strings identifying the Actions run and attempt. Use a full rerun for fresh evidence from every producer. |
| `jobs`, `steps` | Outcomes from the five direct dependencies and their named steps. Setup, post-job or upload failures can fail a job even if its listed tests passed. |
| `tests` | Per-suite counts of passed, failed, skipped and missing required controls. Missing suites have no entry. Python line and branch counts give combined coverage as the sum covered divided by the sum measured. |
| `reproducibility` | Verified fixture observations, replay and original digests, isolation, tamper rejection and recorded match count. Null if the full group could not be verified. |
| `status` | Overall result for the five producers and their evidence. Confirm the reporting job and artifact upload separately. |

**Passed** requires successful jobs, successful named steps and valid evidence. **Failed** records a failure even when another step is missing. **Skipped** identifies a step or job GitHub explicitly skipped. **Not executed** (`not_executed`) means no recognized outcome was supplied. **Blocked** covers cancellation or missing or invalid evidence needed to certify success. Skipped or absent required steps block the overall result. Ordinary platform-specific test skips remain visible in counts. Required Python and browser controls must run and pass.

Retention periods are upper limits. A full rerun can remove earlier artifacts from the run listing even when names include the attempt. Save the reviewed files before rerunning if you need to compare attempts.

## Release verification and recovery

1. Open the workflow for the exact candidate. Match the source, tested commit, run and attempt. Check the result of every producer and the report upload. A PR result does not certify a later main commit.
2. Download the matching artifact from Actions. For example, use `gh run download RUN_ID --pattern 'quality-*-RUN_ID-ATTEMPT' --dir .artifacts/review` with the actual numbers and a fresh destination. Compare the decisions, coverage, counts and audit outcomes with the run. Treat reports as evidence from the checked-out code. They cannot authenticate the author or authorize a release.
3. If installation failed, check the pinned tool versions and lockfile consistency first. Rerun the entire workflow for transient failures. Never waive a failed dependency or secret scan. If a real credential leaked, revoke it before sharing diagnostics.
4. If a suite failed, check the first failed step. Reproduce locally with the commands above. The test wrapper prints counts and hashed failure IDs. It deliberately omits raw test output. Check ports 3210 and 8210 for the browser suite. For timeouts, inspect worker cleanup, resource limits and service readiness before considering deadline changes.
5. The report runs after ordinary upstream failures and exits nonzero for failed or blocked evidence. A cancelled workflow, invalid run identity, missing checkout or failed upload can leave no artifact. Treat an absent report as unverified. Use a new attempt to recover. Never substitute an older artifact.

The [release checklist](verification.md#release-readiness) records additional packaging and approval requirements.
