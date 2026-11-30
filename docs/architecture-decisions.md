# Architecture decision records

These decisions are proposed for Stage 2 approval. The owner previously approved the initial stack and P0 replay scope.

## ADR-001 | One local service and SQLite

**Decision** Use one FastAPI worker, SQLite and a versioned SQLAlchemy repository boundary.
**Alternatives** A CLI-only product would reduce release scope. PostgreSQL with a durable queue would support multiple writers with additional operation and migration work.
**Consequences** One active run and local data storage suit the planned demo. Reconsider after evidence of concurrent jobs or sustained lock contention. Alembic and backend-neutral repository tests maintain a PostgreSQL path.

## ADR-002 | Shared release evaluator

**Decision** Use a deterministic core as the authority for release gating. Score evidence from policy, grounding and task checks. Add AI evaluators as explicit adapters.
**Alternatives** LLM-only judging would simplify some metrics and weaken repeatability. Duplicating decisions in UI or CI would increase drift.
**Consequences** Pin rule and engine versions and keep all delivery surfaces on one decision contract. Add AI signals to gating only after calibration and an explicit policy revision.

## ADR-003 | Portable bounded JSON and offline replay

**Decision** Export a versioned JSON envelope containing a redacted snapshot, expected decision and canonical digests.
**Alternatives** An archive adds file-management and parser concerns. A database reference would require access to the original environment.
**Consequences** P0 replay is portable and independent of credentialed services. Use fixed format limits and known local engine versions. Digests detect damage and changes but provide no signer identity.

## ADR-004 | Observe at the trusted tool boundary

**Decision** Apply bounded policy checks to projected events from trusted adapters and simulated tools.
**Alternatives** Post-hoc self-reported model traces offer simpler integration. An isolated arbitrary-code worker pool supports broader integrations at higher security cost.
**Consequences** Stronger provenance for the initial scenarios within a limited trust model. Expand runtime privileges, isolation and adapter coverage only through reviewed designs.

## ADR-005 | Runnable local release and Apache-2.0

**Decision** Ship a reproducible, CPU-only container release. The owner approved Apache-2.0 for original project work. Its terms include an express patent grant.
**Alternatives** Hosted execution adds provider and operational considerations. MIT offers a shorter permissive text.
**Consequences** Keep the core demo free of incremental hosting and API expenses. Review exact release dependencies, images, datasets and models before redistribution. [License review](licensing.md) · [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0)

## ADR-006 | Durable admission and supervised execution

**Decision** Persist the run reservation before HTTP 202 and supervise trusted execution outside the API process. Bind finalization to the reservation token.

**Alternatives** Synchronous in-process execution is simpler and depends on cooperative cancellation. A durable distributed queue adds a service beyond P0's single-run need.

**Consequences** A disconnected client can recover its run by key. A stuck fixture cannot retain the slot indefinitely. A lost writer fails closed until recovery. [Run lifecycle](LLD.md)
