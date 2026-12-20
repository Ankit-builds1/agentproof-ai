# AgentProof AI high-level design

**Stage** Plan
**Status** Proposed for owner approval

## Review guide

- [Low-level design](LLD.md) and [database schema](database-schema.md)
- [HTTP and SDK contracts](interfaces.md) and [OpenAPI](openapi.yaml)
- [Evaluation and policy engines](evaluation-policy.md) and [portable report and replay contract](failure-report.md)
- [Security and privacy](security-architecture.md), [testing and benchmarks](verification.md), and [deployment and automation](deployment-automation.md)
- [Architecture decisions](architecture-decisions.md), [implementation backlog](implementation-backlog.md), and [risk register](risk-register.md)

## System context

Agent developers register trusted adapters and use a versioned evaluation suite to compare agent configurations. Reviewers inspect an evidence-linked release decision and can replay a redacted report on a different CPU-only machine. CI consumes the same decision as the application. P0 supports one local owner, one run at a time and synthetic fixtures. A release decision covers an explicit suite, policy, agent configuration, evaluator and recorded trace.

```mermaid
flowchart LR
    Dev[Agent developer] --> SDK[Python SDK]
    Dev --> CLI[Local CLI]
    Reviewer[Reviewer] --> UI[Next.js dashboard]
    CI[GitHub Actions] --> CLI
    SDK --> API
    CLI --> Core[Runner and shared decision service]
    UI --> API[FastAPI v1]
    API --> Core
    Core --> Adapter[Trusted agent adapter and simulated tools]
    Core --> Store[(SQLite via SQLAlchemy)]
    Core --> Bundle[Redacted JSON failure report]
    Bundle --> Replay[Offline CLI replay]
    Replay --> Core
```

## Components and data flow

1. Versioned agent configuration, scenarios, reference facts and policy rules form the run manifest. Components validate and resolve references before execution.
2. A local trusted adapter runs each scenario with a bounded clock and simulated tools. The recorder assigns ordered events and captures only schema-approved facts. The runner records start and terminal markers and captures policy inputs at the trusted tool boundary.
3. The evaluator validates completeness, runs deterministic task, grounding and policy checks, and emits one decision and scorecard. CLI, API and UI consume that result.
4. An atomic transaction persists the final trace, manifest, decision and findings. A portable report embeds replay inputs and the stored expected decision. An offline process decodes and verifies the report before running the same evaluator.
5. A reviewed, public-safe recorded report may become a test fixture. CI checks that the original failure remains detectable on every relevant change.

## Deployment

```mermaid
flowchart TB
    subgraph Host[Local Docker Compose host]
      Browser[Browser on loopback] --> Web[Next.js on loopback]
      Web -->|Allowlisted reads and packaged fixture submission| API[FastAPI single worker]
      API -->|One writer| Volume[(SQLite persistent volume)]
      API --> Demo[Supervised trusted fixture process]
      CLI[Host or Compose CLI] -->|Run or read through API| API
    end
    Runner[GitHub hosted runner] --> Output[Sanitized JSON reports and test results]
    File[Portable report] --> Offline[Offline CLI on any supported host]
```

The API is reachable by the internal web service and by a loopback host binding for local SDK and CLI use. Offline replay needs neither service. P0 limits a suite to 20 cases and 1,000 events per case, with one active run and short write transactions. The service accepts jobs asynchronously while a supervised child handles trusted execution. Benchmark the eight-case reference suite against the 60-second target on a documented 2-vCPU / 4-GB CPU-only setup.

## Scale and budget

SQLite and a single bounded execution slot keep deployment and recovery simple for P0. Add PostgreSQL when multiple application writers, concurrent jobs or measured lock contention justify it. Consider a durable worker queue if run lifetimes outgrow request timeouts or require background recovery. Use separate ports, contracts and evaluation adapters for P1 work, with paid providers gated behind approval. The core demo expects ₹0 in incremental API and hosting costs.
