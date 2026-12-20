# AgentProof AI software requirements

**Status** Stage 1 approved with owner refinements

## Functional requirements

| ID | Requirement | Acceptance check |
| --- | --- | --- |
| FR-01 | Register a stable agent identity and immutable agent versions through the Python SDK and API. | Register two versions and retrieve their identifiers and configuration metadata. |
| FR-02 | Load a versioned evaluation suite and policy configuration. | Reject invalid schemas and record the exact suite, evaluator, policy and agent revisions used. |
| FR-03 | Execute trusted fixtures with mock tools and capture ordered, redacted events. | Trace the call, approval, result, retry and final status where applicable. Preserve event references upon storage and retrieval. |
| FR-04 | Check structured task completion, expected tool and argument schemas, approval ordering, step and time budgets, and source-backed answers. | Detect planted defects with rule identifiers and evidence. Grade unsupported or uncheckable claims explicitly. |
| FR-05 | Generate an explainable scorecard with a deterministic critical-failure decision. | Each gated decision has reason codes. A critical violation blocks a release at any overall score. |
| FR-06 | Show stored runs with read-only decisions, comparison and a trace timeline. AP-06.2 also allows confirmed submission of packaged fixtures in the local workspace. | From a failed check, navigate to the supporting event or evidence reference. Results originate from stored runs. |
| FR-07 | Provide a CLI with JSON and human summaries, consumed by GitHub Actions. | Exit 0 for pass, 1 for evaluated failure and 2 for invalid input or execution error. A failed gate prevents the configured deployment step and still publishes sanitized diagnostics. |
| FR-08 | Package the demo and evidence for independent review. | Run the demo from the README in a clean environment and navigate actual results, docs and all eight lifecycle evidence entries. |
| FR-09 | Export and replay a portable, versioned failure bundle offline. | Remove credentials and network access, verify integrity, and reproduce the normalized decision from the embedded recorded inputs. A change that removes critical trace evidence cannot produce a passing decision. |
| FR-10 | Use recorded failures as regression fixtures. | Pin the original bundle and expected outcome, run it in CI and fail the regression check if the blocked outcome or its required reason changes. |

## Non-functional requirements

- Validate schemas at SDK, API and CLI boundaries. Limit inputs, steps and runtime. Suppress raw payload logging and redact before persistence, exports and CI artifacts.
- Record supported, observable metadata. Exclude private model reasoning. Treat recorded text and retrieved sources as data. Use only trusted adapters and synthetic or licensed fixtures.
- Add a source-linked evidence snippet or explicit missing-evidence status to grounding results. Preserve failures and measurement limits in reports. Mark unavailable token or cost data explicitly.
- Guarantee stable ordering and normalized score and gate results for identical deterministic inputs. Reject duplicate event sequences or corrupt manifests according to a versioned contract.
- Keep the default service local and constrain outbound traffic for fixtures. Default release target is a reproducible containerized demo. Review auth, access control and retention separately before any public write API.
- Use representative unit, integration, CLI and browser tests. Target at least 85% coverage for critical core modules where practical. Record coverage, timing and environment from actual test runs.
- Initial performance target is completion of the eight-case fixture suite within 60 seconds on the documented CPU-only reference setup, excluding dependency downloads and image build. Confirm the threshold in Stage 2 and measure in Stage 4.
