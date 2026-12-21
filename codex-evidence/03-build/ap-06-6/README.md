# AP-06.6 integration verification

21 December 2026 IST · [Draft PR #10](https://github.com/Ankit-builds1/agentproof-ai/pull/10) · [Changed files](https://github.com/Ankit-builds1/agentproof-ai/pull/10/files) · [Latest checks](https://github.com/Ankit-builds1/agentproof-ai/pull/10/checks)

The owner requested an end-to-end check of the existing local product, fixes for reproducible defects, independent review and a draft PR. The participant confirmed the Codex UI showed GPT-6.3 Astra with High reasoning. Codex used the local terminal, Git, GitHub CLI, test runners, browser captures and separate review agents for architecture and security. Merge and deployment remain outside this authorization.

## Starting point

Fetched `origin/main` and verified a clean local main at [02861f4](https://github.com/Ankit-builds1/agentproof-ai/commit/02861f460a3e90267e3ce1d90f6465741bcfed66) with [five successful jobs](https://github.com/Ankit-builds1/agentproof-ai/actions/runs/50789662642). Reviewed prior milestone evidence, architecture, API, CLI, SDK, migrations, frontend and CI. Created `codex/ap-06-6-final-integration`. Docker client and daemon 29.9.2 and Compose v5.6.1 responded. No application Dockerfile or Compose manifest was present.

The Windows baseline passed Ruff lint and format, mypy, OpenAPI, 220 Python tests with two symlink skips, TypeScript, 76 Vitest tests, the production build, npm audit and nine Chromium tests.

## Real workflow

Playwright ran the built Next.js application against FastAPI and a migrated temporary SQLite file. The [journey](../../../frontend/e2e/foundation.spec.ts) checked the starting count, submitted both fixtures from Runs and observed two new, finalized records. Both pinned support-suite revision 2 and support-policy revision 2. The CLI controls produced the same verdicts and scores.

| Agent revision | Result | Score | Non-passing findings | CLI exit |
| --- | --- | ---: | ---: | ---: |
| support reference-2 | PASS | 100% | 0 of 34 | 0 |
| support faulty-2 | BLOCKED | 79.41% | 7 of 34 | 1 |

The browser checked stored IDs, revisions, scores, sealed traces and digests, followed a finding to its focused event, checked all seven non-passing findings and event references, and followed a comparison link back to its case and sequence. The Faulty download matched the API bytes. Inspection and replay went through Python. The reproduced decision matched the recorded object, including findings, references and decision digest. Passing export returned 409.

An edited score failed integrity checks. A test copy with a recomputed envelope digest failed replay comparison. Unsupported schema, duplicate keys and malformed JSON failed. History and the original evidence response stayed unchanged. Separate API, SDK, CLI and component tests exercise service outages, authentication, timeouts, invalid responses, missing records, damaged or incomplete traces, interrupted runs, duplicate keys and paging. The UI-only failure simulations are separate from the live fixture journey.

## Findings and review

| Severity | Reproduction and impact | Resolution |
| --- | --- | --- |
| High, integrity | A passing decision with a recomputed digest and a dangling event reference still returned HTTP 200 in details while investigation failed. Counts could include the pass. | [Check references in storage](https://github.com/Ankit-builds1/agentproof-ai/commit/3c00a9600a56bf718bdce6a940756579293cd69c) before finalization and on reads. The regression exercises absent cases, sources and events across six reads, including a damaged record outside the visible page. They return 503. |
| Low, compatibility | Python accepted integer negative zero as zero. Strict comparison in Node rejected a valid zero-score report with 422. | [Normalize the comparison copy](https://github.com/Ankit-builds1/agentproof-ai/commit/25cf28e8ad9d8bf598b161db5b6d6ba9eb1104a6) only after Python verifies the original bytes. A changed score still fails. |
| Low, polling | Advancing a suspended tab by 80 seconds caused an extra read beyond the 75-second window. | [Check before every poll](https://github.com/Ankit-builds1/agentproof-ai/commit/76f385229ccb58d2612a264c35f203cd3ad1c2d4). The timer test now observes one initial read, no late read, and one explicit retry. |
| Accessibility | White text on the hovered primary button measured 4.42 to 1. Shared page titles obscured route changes. | [Adjust the hover color and page titles](https://github.com/Ankit-builds1/agentproof-ai/commit/6ae5f3ee08bb7b67523b45aba257d25c3fa9f320). Contrast is now 4.98 to 1. Browser checks match titles to headings. |
| Test reliability | [Initial hosted run](https://github.com/Ankit-builds1/agentproof-ai/actions/runs/50794746459) timed out at Confirm run. Overview and Runs share a trigger during navigation. | [Wait for Runs, an enabled trigger and the named dialog](https://github.com/Ankit-builds1/agentproof-ai/commit/870e09e108222890f0f52035ebe7b4a65e7952dd) before continuing. No timeout increase or retry. |

The architecture reviewer verified rejection of invalid case, source and event links and the delayed-poll fix. The separate security reviewer reproduced a zero-score report and checked that changing its score still fails. Both reported no remaining blockers for the trusted-local scope. See the [security assessment](../../../docs/security-architecture.md#integration-review-boundaries). A build with a disposable token marker had zero matches across 232 files under `.next`. This check covers that build only.

## Captures and resource checks

These [Playwright captures](../../../frontend/e2e/accessibility.ts) come from a focused two-run session on the application changes in 6ae5f3e. The later wait change affects test navigation only. Desktop uses 1440 × 990. The 390 × 844 mobile viewport captures the full scrollable page.

| View | Desktop | Mobile |
| --- | --- | --- |
| Overview | [Desktop](overview-desktop.png) | [Mobile](overview-mobile.png) |
| Runs | [Desktop](runs-desktop.png) | [Mobile](runs-mobile.png) |
| Faulty details | [Desktop](details-desktop.png) | [Mobile](details-mobile.png) |
| Trace and findings | [Desktop](trace-desktop.png) | [Mobile](trace-mobile.png) |
| Comparison | [Desktop](compare-desktop.png) | [Mobile](compare-mobile.png) |
| Report and reproduced decision | [Desktop](replay-desktop.png) | [Mobile](replay-mobile.png) |
| Connection | [Desktop](connection-desktop.png) | [Mobile](connection-mobile.png) |

Reviewed the captures and verified keyboard navigation, focus outlines, expansion and event selection. Fourteen axe scans using WCAG 2.0 and 2.1 A and AA tags reported no violations after the fixes. Document width stayed within 1440, 390 and 320 pixels on all seven views. Chromium viewport checks do not establish physical-device support, screen-reader usability or full WCAG conformance.

A [component test](../../../frontend/tests/trace.test.tsx) exercised 20,000 synthetic events and 1,000 findings, with 20 of each rendered at once. Filtering reached the last event and findings navigation selected the expected event. The live upload check accepted an exported report padded with JSON whitespace to exactly 16 MiB and returned 413 for one byte more. This measures the wire boundary only. Verification still buffers bounded inputs and comparing two runs retains two projections. Run filters cover one five-record page. Above 200 executions the dashboard withholds global verdict counts. No throughput, memory ceiling or latency benchmark was established.

## Reproduction and results

From the checkout root, run the [Python checks](../../../README.md#local-python-verification), `uv run --locked python -m openapi_spec_validator docs/openapi.yaml` and both [CLI profiles](../../../README.md#cli-quickstart). Use disposable data for migration tests. Follow the [frontend commands](../../../docs/ap-06-foundation.md#verification-and-production-build) with Node 24.14.0 and npm 11.15.0. Use the focused invocation there to regenerate a two-run session. IDs and timestamps change between runs.

- Local Windows verification passed locked sync, Ruff lint and formatting (100 files), mypy (37 source files), OpenAPI validation and 220 pytest cases. Two symlink cases skipped because the host could not create symbolic links. Starlette issued a TestClient deprecation warning.
- A clean `npm ci` passed audit with zero reported vulnerabilities, strict type checking, 82 Vitest tests, the production build and all 10 Chromium tests.
- [Quality on 870e09e](https://github.com/Ankit-builds1/agentproof-ai/actions/runs/50795868187) passed all five jobs. Python quality ran 222 tests with 89% combined statement and branch coverage. Windows fixture lifecycle passed 94 tests. Dashboard quality passed 82 Vitest and 10 Playwright tests. Dependency audit reported no known vulnerabilities. Secret scan reported no leaks.

Check the [current PR head](https://github.com/Ankit-builds1/agentproof-ai/pull/10/checks) separately before merging. The [deployment strategy](../../../docs/deployment-strategy.md) records the remaining packaging and production review work.
