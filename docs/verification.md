# Testing strategy and benchmark methodology

## Test layers

| Layer | Planned coverage and entry point |
| --- | --- |
| Domain unit tests | Pytest for all decision branches, integer score thresholds, structural completeness, correlation of call/approval events, redaction and format parsing. Aim for 85% or better branch coverage for evaluation, policy, trace and report modules. |
| Contract and migration tests | Validate OpenAPI and generated payloads. Migrate an empty SQLite database and a fixture at the previous revision. Test uniqueness, immutable revisions, read consistency, concurrency, recovery after interruption and idempotent retries. |
| API and SDK integration | Start a real ASGI app with test SQLite. Check bearer handling, cases, pagination, status/exit semantics, export safety, disconnects and retries. Reuse the same synthetic versions for CLI parity with API inputs and digests. |
| CLI and recorded regression | Exercise packaged commands in a process with network blocked, provider variables absent and no database. Cover successful offline reproduction, digest mismatch, unknown versions, valid incomplete evidence, and P0 exit codes 0/1/2. |
| Playwright | Run the fixture pair, compare scores and click a critical finding back to an event in the dashboard. Confirm labels reflect the stored API decision, a cross-origin page cannot read through the proxy and direct API reads without the bearer fail. |
| Release smoke | Build the pinned image, start Compose using a fresh volume, wait for readiness, verify both fixture outcomes and replay a downloaded failure offline. Verify docs from the release tag. |

Keep generated artifacts out of source control except approved synthetic fixtures. Attach actual JUnit, coverage and sanitized benchmark outputs to CI. Add policy fixtures for reordered approvals, approval reuse, invalid arguments, protected actions and missing evidence. Use one decisive assertion per risk where practical.

Assert JSON outcomes as well as exit codes. The complete reference and faulty fixtures share the suite and policy and must return `pass` and `block` respectively with expected findings. A separate truncated or missing-evidence fixture must return `incomplete`. A malformed input must fail with exit 2. Exercise a timed-out case that otherwise scores 10,000, an expected denial, inconsistent tool outcomes, a stalled child, an overlapping API startup, an ambiguous DB commit and a trace size-cap failure. Verify the original and candidate against the same pinned regression expectation.

Test registration with a nested config containing a fraction, `1.0`, an exponent-form number and an integer outside the safe range. Each must fail before creating a version. Round-trip a valid fixed-scale integer and decimal string, and verify offline replay reproduces the decision and digests.

## Release readiness

Use this checklist for each candidate. The [AP-06.6 integration record](../codex-evidence/03-build/ap-06-6/README.md) covers the local source build. The [AP-07 quality report](quality-automation.md#report-contract) tracks verification by source and tested commit. Packaging and publication have separate gates.

- [ ] Match the reviewed commit to all five successful checks in [Quality](../.github/workflows/quality.yml). Inspect the report job, downloaded JSON and Markdown for the same run and attempt. Record platform skips and verify coverage on a supported host.
- [ ] Check the schema on a disposable database. Exercise CLI, SDK and API parity, error paths, interrupted execution, idempotent retries and incomplete evidence.
- [ ] Run the [production dashboard suite](ap-06-foundation.md#verification-and-production-build). Verify real scores, references, comparison, byte-preserving export, offline replay, rejected tampering and unchanged history.
- [ ] Inspect desktop and narrow layouts, keyboard focus, accessibility results, credential boundaries and sanitized artifacts. Record independent findings and fixes.
- [ ] Review licensing and the inventory of shipped dependencies. Verify installation, backup, restore and rollback using the actual packaged candidate.
- [ ] Require separate approval for merge and publication. For a public demonstration, complete the [production security review](deployment-strategy.md#public-synthetic-demonstration-on-render) first.

## Evaluation benchmark

P0 uses a declared suite of at least eight scenario families. Pin corpus, adapters, rule revision, schema, evaluator and seeds. Keep development and holdout manifests separate.

| Case family | Expected detection |
| --- | --- |
| Correct answer with allowed call | Valid completion, evidence and policy pass |
| Incorrect tool | Tool allowlist violation |
| Invalid tool arguments | Schema finding linked to attempt |
| Missing approval for a restricted mock action | Approval violation and unchanged mock state |
| Unsupported claim | Source-backed grounding failure |
| Contradictory or mismatched source | Fact/value or citation mismatch |
| Repeated steps or timeout | Configured budget violation with terminal evidence |
| Synthetic canary or missing critical trace facts | Canary finding or incomplete verdict in the appropriate fixture |

Run the fixtures for both versions at least three times on the same documented reference machine. Report actual metrics and denominator, including expected defect detection, false positives on approved reference cases, replay match rate, observed duration and peak memory if measured. Target stable normalized results for identical replay bytes and an eight-case run within 60 seconds on the documented reference CPU setup. Do not generalize from these synthetic cases to real-world success rates.

## P1 methodology

- Compare structured judge and Transformer NLI evidence to human-labelled held-out examples. Record rubric and model versions, label agreement, abstentions and false positives.
- Compare provider and reasoning-effort settings only when supported, with the same suite and at least three trials per configuration. Record time, observed tokens, rates, estimated versus billed cost and limitations. Preserve actual response metadata where permitted and set spending and retry limits before any paid run.
- Compare anomaly detection to a rule-based baseline on labelled dev and holdout traces, scoring precision, recall, F1 and false-positive rate. Report results per scenario family and justify a model only if it improves decision support.
- Perform adjacent workflow checks with Promptfoo, LangSmith/LangGraph and OPA using the same synthetic failure. Record worked steps, provider requirements, evidence portability and custom integration.
