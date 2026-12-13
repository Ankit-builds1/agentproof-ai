# AP-04 portable failure reports

## Generate, inspect and replay a report

```text
uv sync --locked
uv run --locked agentproof run --fixture reference --json
uv run --locked agentproof run --fixture faulty --report-out failure.agentproof.json --json
uv run --locked agentproof inspect failure.agentproof.json --json
uv run --locked agentproof replay failure.agentproof.json --json
uv run --locked agentproof regress tests/fixtures/recorded --json
```

The reference exits 0. The faulty fixture exits 1 and writes a portable report. Choose a new `.agentproof.json` path in an existing local directory. The exporter publishes the fully validated file atomically and refuses to overwrite an existing file. Report paths must be local and free of symlinks or reparse points, and the destination filesystem must support hard links.

Copy the report to a clean machine with the matching AgentProof Python package. Run the installed `agentproof replay` command there. Replay needs the report and the installed package with its dependencies. It ignores provider and database configuration and does not run the agent. Use `inspect` to verify the report and print its version, verdict, score, finding count and digests without printing the evidence.

| Command | Exit 0 | Exit 1 | Exit 2 |
| --- | --- | --- | --- |
| `run` | Passed | Blocked or incomplete | Invalid input or execution error |
| `inspect` | Verified report | — | Invalid, incompatible or mismatched report |
| `replay` | Reproduced pass | Reproduced block or incomplete | Invalid, incompatible or mismatched report |
| `regress` | All pinned expectations matched | A pinned expectation changed | Invalid or incompatible input |

## What the report proves

The envelope embeds the pinned manifest, projected trace and original normalized decision. The latter includes the score, findings, event references and grounding source IDs. `payload_digest` is the SHA-256 digest of RFC 8785 canonical JSON for the envelope without that field. The decision also contains independent manifest and trace digests. Replay evaluates the embedded snapshots, compares the full canonical decisions, and returns the computed decision with both decision digests.

These digests detect damage and disagreement between the inputs and the result. Anyone who can edit a file can recalculate its digests. The format carries no signature or proof of who recorded the evidence. A rehashed report with missing critical evidence can reproduce an incomplete result or fail comparison. It cannot reproduce a passing decision from that evidence. [Format and limits](failure-report.md)

## Recorded regression

The checked-in synthetic failure is paired with review metadata that pins the report digest, engine version, historical wheel digest, expected status and observed failure evidence. Regression recomputes the decision and verifies those expectations against it. To rebuild the pinned historical wheel, extract a Git archive of `453720aed099b47585511dbe8072b7129d4c46e8`, run `uv build` from that source, then check the wheel SHA-256 against the fixture metadata before installing it. Use a separate offline environment to check an older engine that the current package cannot reproduce. Historical execution does not establish candidate compatibility. [Recorded expectations](../tests/fixtures/recorded/expectations.json)

The Linux Quality workflow generates a fresh synthetic report, moves replay into a separate network namespace and checks the original verdict, findings and digests. Its artifact upload remains limited to sanitized test and coverage reports. [Quality workflow](../.github/workflows/quality.yml)
