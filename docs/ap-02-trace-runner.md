# AP-02 trusted fixture execution

## Local entry point

Install the locked environment with `uv sync --locked` and migrate the local SQLite file with `uv run --locked python -m alembic upgrade head`. For an end-to-end example and regression tests, run:

```text
uv run --locked python -m pytest tests/unit/test_trace.py tests/integration/test_ap02_execution.py tests/integration/test_migrations.py
```

The library entry point is `LocalRunService(engine)` as a context manager. Pass the file-backed engine created by `create_sqlite_engine`, a `RunRequest` with a UUID request key and registered revision IDs, and the matching `RunManifest` to `run`. A local caller may set a deadline from just above zero to 60 seconds and pass a `threading.Event` for cancellation. `get(run_id)` reads the verified stored record. This milestone ships a local library. A network API and release decisions arrive in later milestones.

## Runtime and storage

- The installed support fixture pins adapter revision `1` and two simulated tool schemas. The fixtures use synthetic data and expose fixed reference and faulty profiles. The manifest cannot select a Python module, command or external tool URL.
- The runner matches the canonical digests of the checked-in support suite and policy before admission and again inside the worker. Executing a new fixture revision requires a reviewed update to the installed allowlist.
- An exclusive OS file lock protects the database directory. The SQLite transaction couples one slot with one run and an ownership token. Same-key same-input requests return the existing record. Conflicting input or a second request while active cannot replace it.
- The parent starts the installed worker in an isolated Python mode and a private working directory with a minimal environment. An input pipe carries one bounded manifest, then stays open as the liveness signal. A child exits when that pipe closes. The parent limits stdout frames and queued data, enforces the wall deadline and terminates and reaps before finalizing or releasing. The process boundary supports trusted fixtures.
- The tool wrapper records projected attempts, decisions and response status. It validates arguments and checks policy before simulated state changes. Reports omit raw arguments, results, exceptions, prompts, private reasoning and environment values. Claim IDs and scalar values are pinned to the installed fixture projection.
- The recorder enforces case order, contiguous per-case sequence, virtual time, event shapes, known tool schemas, correlated tool events and seal counts. It keeps a valid prefix with a null seal on failure. Stable canonical JSON and a SHA-256 digest use the AP-01 format. Reads recompute the digest and reject damaged records.

| Result | Stored behavior |
| --- | --- |
| Normal protocol completion | `finalized` with outcome `completed` and a sealed trace. This describes execution and does not infer a release verdict. |
| Interrupted or invalid stream with valid evidence | `finalized` with a typed failure outcome and an unsealed trace. |
| Failure before any valid evidence | `execution_error` with no trace. |
| Reservation left by a previous owner | `abandoned` after verified volume ownership at startup. |

A failed database finalization retains the slot and stops new admissions until recovery. If child termination cannot be confirmed, the process retains the volume lock until it exits. The AP-02 migration extends `0001_registry` without changing registered input revisions. [Schema](database-schema.md) · [Security boundaries](security-architecture.md)
