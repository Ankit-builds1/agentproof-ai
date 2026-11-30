# AgentProof AI product requirements

**Status** Stage 1 approved with owner refinements

## Product

AgentProof AI helps an agent developer answer whether a change should pass a release gate and which recorded event explains a failure. The primary users are AI engineers and small teams maintaining Python agents with tool access. A reviewer or judge should be able to run the same demo from a clean checkout and inspect the evidence behind each decision.

## First demonstration

Register two versions of a support agent using a versioned synthetic knowledge base and simulated tools. Run the same suite and policy version against both. The reference version passes. The deliberately faulty version triggers expected findings such as invalid arguments, an unauthorized simulated action, missing evidence and budget exhaustion. Open the failed run, follow the finding to its trace event or evidence span, compare the two scorecards and inspect the CI gate outcome.

## Priorities

| Priority | Scope |
| --- | --- |
| P0 | Agent and version registration, generic Python SDK, versioned suites and policies, trusted runner, redacted traces, deterministic task/grounding/security checks, scorecards and trace investigation, side-by-side version comparison, portable reports, offline replay, recorded-failure regression, CLI/API/dashboard/CI decision parity, tests, docs, evidence pack and runnable release. |
| P1 | Schedule regression workflows and prioritize structured LLM evaluation, source-linked retrieval with embeddings, Transformer NLI and LangGraph evaluation orchestration. Evaluate Qdrant, provider and reasoning-effort benchmarks, interpretable anomaly detection, interactive trace graphs and Z3 bounded checks using the criteria in the Stage 2 plan. |
| P2 | Advanced deep learning anomaly detection, additional integrations, distributed execution, broader formal verification, enterprise governance and multi-tenancy. |

The first release assesses recorded behavior under specific suite and policy versions. The core demo uses deterministic fixtures and a local source corpus. P1 AI-based evaluators would add measured signals with their own limitations.

## Success measures

- From a clean checkout, follow the README and run a CPU-only Compose demo without provider credentials.
- Run both agent versions through the same suite of at least eight controlled cases. An expected finding is present for every deliberately seeded failure, and the reference version passes.
- Resolve every critical violation to its rule and evidence where the run is complete. Incomplete or invalid traces produce an explicit invalid or incomplete status and cannot pass the gate.
- Show a passing and a blocked gate from the same underlying evaluation logic. Direct CLI smoke tests and GitHub Actions must verify both outcomes.
- Make results reproducible for identical trace, policy, evaluator and dataset versions after excluding run identifiers and timing from normalized comparison.
- Export a redacted, digest-checked report from a failed run. Replay it offline with no database or provider credentials and use the original failure as a fixture for future regression checks.
