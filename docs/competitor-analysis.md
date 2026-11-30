# Competitor analysis

**Reviewed** 30 November 2026
**Method** Preliminary review of first-party docs and source repositories. Unverified behavior remains an open comparison question.

| Product | Evaluation, observability and comparison | Security, policy, replay and CI | Availability and follow-up |
| --- | --- | --- | --- |
| LangSmith and LangGraph | Online and offline evals, datasets, traces, custom evaluators and experiment comparisons. Trace examples can become regression cases. | LangGraph can resume a checkpoint and re-execute downstream calls. Compare custom policies and release gating on recorded, offline inputs. | LangSmith offers hosted and self-hosted deployment options. LangGraph is a separate open-source project. [LangSmith evaluation](https://docs.langchain.com/langsmith/evaluation) · [LangGraph replay](https://docs.langchain.com/oss/python/langgraph/use-time-travel) |
| Langfuse | OpenTelemetry-oriented tracing and an evaluation lifecycle spanning live traces, datasets, experiments and score comparison. | Custom scores and SDKs support evaluation workflows. Verify how ordered policy checks, failure reproduction and CI gating compose in a clean setup. | Self-hostable with an open-source core. Check the applicable component terms before reuse. [Evaluation docs](https://langfuse.com/docs/evaluation/overview) · [Source](https://github.com/langfuse/langfuse) |
| Arize Phoenix | Trace ingestion, datasets, annotation, evaluators and experiments that compare changes on the same inputs. | Trace inspection and configurable evaluators can support debugging. Verify packaged policy enforcement, CI gate semantics and offline replay. | Self-hostable. The repository identifies Elastic License 2.0. [Phoenix docs](https://arize.com/docs/phoenix) · [Source](https://github.com/Arize-ai/phoenix) |
| DeepEval | Python evaluation framework with trajectory, component and end-to-end evaluation, datasets and benchmarks. | Documents security and policy metrics, guardrails and unit testing in CI/CD. Verify what a portable failure artifact requires across these surfaces. | Apache-2.0 Python library. [DeepEval docs](https://deepeval.com/docs/getting-started) · [Source](https://github.com/confident-ai/deepeval) |
| Ragas | Experiment framework with faithfulness, retrieval, factual correctness and agent tool-use metrics. | Useful grounding and tool-evaluation baseline. Verify what trace storage, replay, security policies and release gates would require in the reference workflow. | Apache-2.0 Python library. [Ragas docs](https://docs.ragas.io/en/stable/) · [Source](https://github.com/vibrantlabsai/ragas) |
| Promptfoo | Evaluations, provider comparisons, OpenTelemetry traces, span assertions and trajectory checks. | Strong direct overlap through security evaluation, guardrails, CI integrations and JSON trace exports. Test how much configuration gives a versioned offline decision linked to exact trace evidence. | MIT-licensed CLI repository. [Tracing](https://www.promptfoo.dev/docs/tracing/) · [CI guidance](https://www.promptfoo.dev/docs/faq/) · [Source](https://github.com/promptfoo/promptfoo) |
| OpenAI Evals | Open-source evaluation framework and benchmark registry. | Compare custom graders and runner outputs against the reference CI artifact. Validate capabilities of any separate hosted surface before making comparisons. | Public open-source repository. [OpenAI Evals source](https://github.com/openai/evals) |
| Open Policy Agent | General-purpose policy evaluation and test framework using Rego. | Documents agent tool calling, policy tests and CI/CD use cases. Compare policy authoring and decision attribution while allowing the agent runner to own traces and fixtures. | Open-source project. [OPA policy testing](https://www.openpolicyagent.org/docs/policy-testing) |

## Differentiation hypothesis

The overlap is substantial, particularly Promptfoo's trace assertions and CI integration and LangSmith's trace-to-regression workflow. A narrower claim is testable. A reviewer can take one redacted failure report, see the exact ordered events and rule version that caused the block, then reproduce the gate decision with the recorded inputs and zero provider calls. Portable export and offline replay are P0.

Stage 2 reviewed the underlying approaches again. Promptfoo documents trace exports and span assertions. LangGraph documents checkpoint replay with downstream nodes re-executed. OPA decision logs can include policy inputs, decision metadata and bundle revisions and support masking. Compare the complete offline gate workflow with these capabilities before making a claim about differentiation. [Promptfoo tracing](https://www.promptfoo.dev/docs/tracing/) · [LangGraph replay](https://docs.langchain.com/oss/python/langgraph/use-time-travel) · [OPA decision logs](https://www.openpolicyagent.org/docs/management-decision-logs)

## Comparison plan

1. Compare the same support-agent scenario with Promptfoo, LangSmith/LangGraph and OPA first. Use synthetic fixtures and documented configurations.
2. Record exact product versions, plan requirements, setup steps, additional custom code, the evidence attached to a failed rule, and what can be reproduced offline.
3. Check Ragas and DeepEval as grounding and tool-accuracy references, and Langfuse, Phoenix and OpenAI Evals for integration opportunities.
4. Report comparable workflows as observed. Keep feature availability and market demand as open questions until supported by a reproducible comparison or feedback from agent developers.
