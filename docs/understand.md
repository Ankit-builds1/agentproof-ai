# Stage 1 | Understand

**Date** 30 November 2026 (IST)
**Status** Approved with owner refinements

## Competition

AgentProof AI is an individual entry for the GeeksforGeeks × OpenAI Build with Codex challenge. GeeksforGeeks' workshop confirmation verifies the 28 November session and describes a month-long contest. The organizer's public announcement confirms the ₹6,00,000 prize pool and awards of ₹3,00,000, ₹2,00,000 and ₹1,00,000. [GeeksforGeeks announcement](https://as.linkedin.com/company/geeksforgeeks-learn-to-code)

The owner-supplied submission instructions require a new standalone project built individually in the challenge window, a public repository with source code and genuine history, AGENTS.md, tests, clear setup, Codex evidence for Understand, Plan, Build, Test, Review, Document, Ship and Automate, and a live URL or runnable release. Publish only material cleared of secrets, confidential code and data. The supplied instructions treat GitHub Actions, Codex pull request reviews, scheduled tasks and reusable Codex Skills as optional. They specify no daily attendance, submissions or commits.

The owner reports the displayed judging weights of 30 for lifecycle coverage and depth, 25 for Codex capability use and fit, 20 for model and reasoning-effort discipline, 15 for working result and engineering craft, and 10 for problem worth solving and originality. Screenshot inspection and independent verification remain pending. Use 27 December as the internal readiness target and 28 December as a provisional organizer date. The exact cutoff remains unverified. [Owner-supplied submission form](https://docs.google.com/forms/d/e/1FAIpQLScmhNGybHj5MBDIqfYy_u_bZWBR7xec9_VbiInaSVbRYESVjg/viewform)

## Problem and recommendation

Developers shipping tool-using agents need to decide whether a changed model, prompt or tool configuration should ship. A plausible final answer can conceal an invalid tool argument, a call attempted before approval or an over-budget run. Reviewing individual trace screens is laborious and release decisions are difficult to reproduce. Tool-agent benchmark research also documents inconsistent outcomes across repeated trials and motivates using domain state and policy checks alongside output evaluation. [τ-bench paper](https://arxiv.org/abs/2406.12045)

Start with a release decision developers can reproduce locally. Run a versioned suite against two versions of a synthetic support agent, capture redacted execution events, evaluate deterministic rules and source-backed answers, and emit one result used by the dashboard and CI. Each critical failure links to a policy revision, scenario and relevant trace events. The result describes the executed scenarios and recorded inputs. [Competitor analysis](competitor-analysis.md)

## Architecture recommendation

```mermaid
flowchart LR
    A[Trusted Python agent and simulated tools] --> B[SDK and bounded runner]
    B --> C[Redacted ordered trace and versioned inputs]
    C --> D[Deterministic evaluation and policy checks]
    D --> E[Scorecard and gate report]
    C --> F[(SQLite)]
    E --> F
    F --> G[FastAPI and Next.js dashboard]
    E --> H[Python CLI and GitHub Actions]
```

Use Python and Pydantic for versioned contracts, a shared local runner/evaluator for the API and CLI, FastAPI for versioned REST and OpenAPI, and SQLAlchemy with Alembic for SQLite persistence and migrations. A single application writer, finite workloads and local storage fit the first release. Use Docker Compose for a reproducible CPU-only release and Next.js, TypeScript and Tailwind for a small dashboard. Test with pytest and Playwright. Retain an OpenTelemetry-compatible event mapping as an adapter seam. Design details and dependency versions belong in Stage 2.

A CLI-only package would ship sooner and leave the required visual investigation workflow incomplete. A service stack with PostgreSQL, a job queue and a vector database would support broader concurrency and retrieval at a higher delivery and operational cost. The recommended modular application covers the first user journey with fewer services. Revisit PostgreSQL and a queue when concurrent jobs, multiple writers or measured load justify them.

## Resources and cost

Plan for a CPU-only development machine with an initial 2 vCPU and 4 GB memory target for the running demo. Measure that target during Test. Expect ₹0 in incremental external API and hosting charges for local execution and a runnable release. CI will use standard GitHub-hosted runners on a public repository and small, short-retention artifacts, subject to account storage terms. [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)

An optional hosted evaluator benchmark requires a separate spend approval and measured tokens. For scale, 120 calls averaging 2,000 input and 500 output tokens consume about 240,000 input and 60,000 output tokens. At illustrative rates of $1 per million input tokens and $5 per million output tokens, that is about $0.54 before retries and any tool fees. Select and price the actual provider before any paid run. [OpenAI API pricing](https://developers.openai.com/api/docs/pricing)

## Milestones

| Dates (IST) | Exit condition |
| --- | --- |
| 30 Nov–3 Dec | Understand deliverables reviewed. After approval, complete HLD, LLD, ERD, API contracts, security boundaries and test plan. Verify GitHub access and bootstrap the approved repository. |
| 4–9 Dec | Trusted fixtures, SDK, versioned inputs, redacted traces, policy checks and the first CLI gate run end to end locally. |
| 10–15 Dec | Add grounding, scorecards, side-by-side results and PR CI. Validate the reference suite before accepting P1 work. |
| 16–19 Dec | Complete offline replay, recorded-failure regression, the dashboard and trace investigation. Start optional P1 work after validating P0. |
| 20–23 Dec | Verify clean setup, negative cases, coverage, review findings and release evidence. |
| 24–26 Dec | Prepare the Docker release, release notes, operating docs, skills and scheduled regression checks. Publish releases with owner approval. |
| 27 Dec | Rehearse the demo, verify public links and prepare the submission for owner approval. |

## Repository and automation

Propose the new public repository `Ankit-builds1/agentproof-ai` with `main` as the default branch. Verify the active GitHub identity and exact repository name before any creation. After explicit approval, use a local `main` with the new repository as `origin`. Use genuine milestone-sized commits and feature branches, with reviewed pull requests and owner approval for significant merges.

Once a testable slice exists, add PR checks for lint, typing, tests, coverage, dependency and secret scans, and the deterministic quality gate. Publish sanitized test outputs and report artifacts. Request Codex PR review when repository access is enabled. Add documented, repository-scoped skills for testing and evidence capture after those procedures work reliably. Use scheduled GitHub Actions for deterministic regressions and a Codex scheduled task for read-only maintenance summaries if the account supports it. Automate Docker smoke tests and release preparation, with publishing controlled by the owner. [Codex GitHub review](https://learn.chatgpt.com/docs/third-party/github) · [Codex skills](https://learn.chatgpt.com/docs/build-skills) · [Scheduled tasks](https://learn.chatgpt.com/docs/automations?surface=app)

Choose Codex reasoning effort by task. Use lighter settings for edits with mechanically verifiable outcomes, medium for routine implementation, and high for architecture, difficult debugging or security review where available. Record the observed model and effort, why the task warranted them and the actual outcome. [Codex model guidance](https://learn.chatgpt.com/docs/models)

## Approval

The owner approved the P0 architecture and public repository creation subject to authenticated account, availability and publication checks. Portable bundles, offline replay and recorded-failure regression are P0. The detailed Stage 2 design awaits review before application implementation.
