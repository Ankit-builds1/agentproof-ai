# AgentProof AI low-level design

## Package boundaries

| Package | Ownership |
| --- | --- |
| `domain/contracts.py` | Versioned Pydantic inputs and outputs, enums, structured diagnostics and the canonical decision projection. |
| `domain/trace.py` | Allowed event projections, ordering, redaction and trace completeness. Owns the recorder contract. |
| `domain/policy.py` | Typed rule validation, trace reducers and evidence-linked findings. |
| `domain/evaluation.py` | Task and grounding checks, aggregation and release gate. Depends only on domain inputs and pure functions. |
| `domain/bundle.py` | Portable report codec, canonical hash, compatibility dispatch and replay comparison. |
| `runner/` | Trusted adapter registry, bounded execution and mock tools. Emits domain events. |
| `application/service.py` | Registration, run lifecycle, persistence transaction and read/export orchestration. |
| `persistence/` | SQLAlchemy models, repository implementations, migrations and session management. |
| `api/`, `sdk/`, `cli/` | HTTP transport, local Python adapter surface and command entry points. |
| `frontend/` | The Next.js proxy admits fixed requests for reads, confirmed packaged fixtures and report processing. The browser pages through runs, polls active records, links findings to events and compares projected evidence. Python verifies every report and owns the decision. |

Python packages live under `src/agentproof/`. Imports point inward from runtime and transport to application or domain. The domain has no SQL, HTTP, network, environment-secret or provider dependency. Shared interfaces are specified in the [SDK design](interfaces.md).

## Agent execution sequence

```mermaid
sequenceDiagram
    participant Client
    participant Service
    participant Repo
    participant Runner
    participant Recorder
    participant Eval as Evaluator
    Client->>Service: Start run with revision IDs and request key
    Service->>Repo: Atomically reserve one active run and pin manifest
    Service-->>Client: 202 Accepted with run location
    Service->>Runner: Supervise trusted fixture subprocess
    Runner->>Recorder: Record case start, observable events, terminal marker
    Recorder-->>Service: Seal projected trace or return incomplete evidence
    Service->>Eval: Evaluate pinned manifest and trace
    Eval-->>Service: Decision, scorecard and findings
    Service->>Repo: Commit final result and release the active slot
    Client->>Service: Poll run location for terminal state
    Service-->>Client: Return persisted state and canonical decision
```

## Run integrity and recovery

The [run store](../src/agentproof/persistence/runs.py) checks finding case IDs and pinned sources against the manifest and resolves event links within the same trace before saving or returning a decision. The same read path serves compact pages, verified aggregates and investigation views. An unresolved reference aborts the read. This checks consistency within a snapshot. It cannot establish authorship or detect every deliberate rewrite of a trusted database.

- Acquire a same-host exclusive OS advisory lock on the local data directory before database recovery or startup. Run one API owner per volume. Reserve the singleton SQLite slot and insert the run in one short transaction. A reservation includes an opaque ownership token. Offline execution and replay open no database and never acquire the slot.
- Require a caller-generated UUID request key. Same key and same canonical request produce the stored result once terminal or the current run state while active. Same key with different input responds with a conflict. A distinct request while active receives a busy error and can retry the original request key.
- Persist the canonical manifest and reservation before returning 202. An application-lifespan supervisor owns the accepted job and is independent of the HTTP connection. Execute trusted fixture code in a child process with a projected, size-limited JSON stream and no database credentials. Enforce a parent-owned wall deadline and event/byte caps. Terminate and reap a stalled child before releasing the slot. The subprocess provides bounded execution for trusted fixtures and is outside the threat model for hostile code.
- Finalize in one transaction conditioned on the current run ID and ownership token. Write the terminal record, findings and replay snapshot before releasing the slot. On an ambiguous commit, reread by request key and ownership token. Retry with the same result only while still owning the reservation. If finalization cannot persist, mark the service unready, retain the slot, and stop accepting new work until controlled restart recovers it. Startup recovery, after acquiring the volume lock, marks any interrupted reservation abandoned.
- A completed, safely projected partial trace may finalize as `incomplete` and is exportable. A fatal worker failure with no usable snapshot becomes `execution_error`. An interrupted reservation found at startup becomes `abandoned`. Both have `decision: null`, cannot pass a gate and cannot be exported. A typed service error distinguishes a busy slot from a database or ownership failure.
- Request handlers never use input to load modules or execute arbitrary code. The configured adapter registry attaches a versioned adapter to each agent version. The actual simulated action passes through the tool wrapper, which writes attempt, decision and outcome events and denies disallowed consequential actions before state mutation.

AP-02 provides the local application service, supervised child, trace recorder and SQLite reservation store. It finalizes execution evidence independently of later scoring. The control pipe carries the manifest and then remains open as a parent liveness signal. Unexpected step timeouts, hard timeouts, cancellation, malformed frames and read failures cannot produce a seal. Unverified worker cleanup retains the local volume lock until the host process exits. [AP-02 guide](ap-02-trace-runner.md)

## Trace contract

Per case, each event has `case_id`, integer `seq` starting at zero, an `event_type`, nullable relative integer `elapsed_ms` and an allowlisted `facts` object. `case_id` and `seq` are the stable evidence reference. The [evaluation contract](evaluation-policy.md) defines the accepted event shape and ordering. The built-in fixture adapter uses a deterministic virtual clock for `elapsed_ms`. A separate monotonic wall clock enforces execution deadlines and records optional performance metrics outside canonical trace inputs. Real adapters can supply observed elapsed times with the same semantics, so cross-surface digest equality applies to identical recorded snapshots only.

The release decision includes `status`, integer `score_bps` or null, stable ordered `reasons`, and immutable manifest and trace digests in the decision envelope. UUIDs, audit timestamps and measured wall-clock metadata outside trustable rule inputs live in the outer run result. Repeated evaluation of the same inputs returns the same normalized decision. An evaluator version change is modeled explicitly.

AP-03 provides the pure `evaluate(manifest, trace)` entry point and the installed `agentproof run` CLI. The evaluator hashes the canonical snapshots it validates and scores. The fixture wrapper and evaluator share the tool authorization rule. The evaluator reconstructs approvals from earlier recorded events and verifies decisions and outcomes independently. [Release gate guide](ap-03-release-gate.md)
