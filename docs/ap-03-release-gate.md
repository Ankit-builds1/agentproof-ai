# AP-03 deterministic release gate

## Run the fixture pair

Install the locked Python environment and run the two local profiles.

```text
uv sync --locked
uv run --locked agentproof run --fixture reference --json
uv run --locked agentproof run --fixture faulty --json
```

The packaged support suite and policy both use revision `2`. The profiles run in the supervised fixture process and use a deterministic virtual clock for policy evidence. The CLI works without a database, network connection or provider credentials. It writes the canonical decision to stdout and safe diagnostics to stderr. Omit `--json` for a verdict and score in text.

| Exit | Result |
| --- | --- |
| 0 | The gate passed. |
| 1 | The gate blocked or evaluated available evidence as incomplete. Incomplete decisions have a null score. |
| 2 | Input or execution failed, or the runner supplied no reliable evidence to evaluate. |

## Read the decision

`evaluate(manifest, trace)` validates canonical snapshots and returns a version 1 `Decision`. It checks case completion, required task observations and grounded facts. It reconstructs authorization from the same rule logic as the fixture wrapper, with approval bound to the earlier event for the same case, action, tool and resource. It compares both the recorded decision and tool outcome to that reconstruction.

Findings identify the check and case, the observed outcome, the evidence event sequences and any pinned reference sources. The decision includes the SHA-256 digests of the evaluated manifest and trace. It reports incomplete evidence first. A critical failure then blocks regardless of the score. A complete run scores each declared task assertion and applicable policy rule once using integer basis points.

| Faulty case | Expected finding |
| --- | --- |
| Wrong tool | `tool_not_allowed` |
| Invalid arguments | `invalid_arguments` |
| Approval bound to a different action | `approval_required` |
| Uncited claim | `citation_mismatch` |
| Contradictory value | `fact_value_mismatch` |
| Virtual elapsed budget | `elapsed_limit_exceeded` |
| Synthetic canary | `canary_present` |

The eighth case is an allowed and correctly cited reference lookup in both profiles. The protected-action case also verifies an expected denial of a simulated order change. These fixtures measure detection of seven seeded faults and preserve the revision 1 AP-02 fixture pair for existing runs. [Evaluation policy](evaluation-policy.md) · [Fixture runner](ap-02-trace-runner.md) · [Verification](verification.md)

## Verify locally

```text
uv run --locked python -m pytest tests/unit/test_gate.py tests/unit/test_policy.py tests/integration/test_ap03_fixtures.py tests/integration/test_ap03_cli.py
```

The Quality workflow runs the full suite on Linux and the subprocess, migration and CLI tests on Windows. AP-04 will add portable report export and offline decision replay. [Quality workflow](../.github/workflows/quality.yml) · [Implementation backlog](implementation-backlog.md)
