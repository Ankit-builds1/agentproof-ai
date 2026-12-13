# Database design

```mermaid
erDiagram
    AGENT ||--o{ AGENT_VERSION : has
    SUITE_REVISION ||--|{ SCENARIO : contains
    AGENT_VERSION ||--o{ EVAL_RUN : tested_in
    SUITE_REVISION ||--o{ EVAL_RUN : used_by
    POLICY_REVISION ||--o{ EVAL_RUN : applied_to
    EVAL_RUN ||--o{ TRACE_EVENT : records
    EVAL_RUN ||--o{ FINDING : produces
    EVAL_RUN ||--o| RUN_DECISION : finalizes
    EVAL_RUN |o--o| RUN_SLOT : holds
```

| Table | Keys and fields | Constraints and indexes |
| --- | --- | --- |
| `agent` | `id` UUID PK, `key`, display name, created UTC timestamp | Unique key. |
| `agent_version` | UUID PK, agent FK, version, adapter ID, canonical config JSON, SHA-256 digest | Unique agent/version. Revisions immutable. |
| `suite_revision` | UUID PK, suite key, revision, canonical suite JSON including approved reference facts, digest | Unique key/revision. Revisions immutable. |
| `scenario` | Composite PK of suite revision FK and case ID, position | Unique suite/position. Case content is held once in the canonical suite JSON. |
| `policy_revision` | UUID PK, policy key, revision, canonical policy JSON, digest | Unique key/revision. Revisions immutable. |
| `eval_run` | UUID PK, unique request key, request digest, agent/suite/policy FKs, canonical manifest JSON and digest, ownership token, state, outcome, timestamps, trace digest and seal JSON | Index created time and agent version/created time. State is running, finalized, execution_error or abandoned. AP-02 finalizes an execution snapshot. The separate release decision is added later. |
| `run_slot` | Singleton integer PK fixed to 1, nullable active run FK and matching nullable ownership token | Stamp a reservation in the same writer transaction that inserts it. Clear with a matching run and token, or under the exclusive service owner lock during startup recovery. |
| `trace_event` | PK of run FK, case ID and seq, ordinal and canonical event JSON containing type, elapsed time and projected facts | Unique run/ordinal. Verify sequence, bounds, membership, seal and trace digest on read and finalization. |
| `finding` | PK of run FK and position, rule/check ID, case ID nullable, evaluation status, evidence refs JSON | Validate event references against the snapshot. Report missing observations through stable diagnostic codes and whatever valid references remain. |
| `run_decision` | Run FK as PK, normalized decision JSON, decision digest, release state | Migration `0003_decisions` stores the decision atomically with trace finalization. The decision binds the manifest and trace digests and carries the score. AP-02 records can lack a decision. |

Use service-level validation for invariants that span tables. Preserve data types through SQLAlchemy repositories using UUID adapters, UTC timestamps and text-encoded canonical JSON. Enable SQLite foreign keys per connection, WAL on the local volume and a bounded busy timeout. Cascade run-retention deletion through trace, findings and decision. Preserve referenced suite, agent and policy revisions as long as retained runs need them. Default to 30-day local run retention with an explicit purge command. Keep promoted synthetic fixtures in source control only after redaction review.

## Migrations and PostgreSQL path

Migration `0001_registry` creates the immutable registry. Migration `0002_runs` adds the execution record, single slot and projected trace rows without rewriting registry records. SQLite triggers protect registry revisions and the agent key against updates. Repository reads verify canonical digests and ordered case indexes. [Registry guide](ap-01-registry.md) · [Execution guide](ap-02-trace-runner.md)

Alembic owns the schema. Run migrations before serving traffic, use batch mode for SQLite table changes, and test upgrades from the preceding schema revision. Use repository contracts without SQLite-specific SQL in domain or service logic. A future PostgreSQL pilot must pass the same repository, migration and concurrency tests. Export versioned application records, import in FK order, compare record counts and canonical digests, then cut over during a maintenance window. Keep the previous SQLite copy for a verified rollback.
