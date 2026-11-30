# Initial risk register

| Risk | Likelihood / Impact | Mitigation and trigger |
| --- | --- | --- |
| A solo build spreads across too many modules | High / High | Require an end-to-end CLI gate in the first build milestone. Move optional work out of the critical path when a P0 acceptance check slips. |
| Existing tools do most of the proposed workflow | High / High | Compare an identical fixture, inspect the portability and provenance of failure artifacts, and revise the differentiation claim using observed results. |
| Partial traces or unstable evaluator results let a bad version pass | Medium / High | Version inputs, validate trace completeness, use deterministic critical policies and give incomplete runs a blocking status. Test failure and retry paths. |
| Traces or CI artifacts retain sensitive payloads | Medium / High | Use field allowlists and redaction before persistence or export. Test nested synthetic sensitive fields and deny arbitrary code execution through the API. |
| A mocked benchmark overstates effectiveness | Medium / High | Document fixture provenance, preserve a held-out suite, and state how the results apply to the tested scenarios. Add model variation only when measured. |
| GitHub identity, repo availability or competition cutoff stays uncertain | Medium / High | Verify the live account and exact name before creation. Track the organizer cutoff as unconfirmed and target 27 December internally. |
| Scope and integrations exceed CPU or account budgets | Medium / Medium | Use a local database and deterministic corpus. Keep optional provider calls budgeted and independent of the required CI path. |
| Redaction removes facts a policy needs for replay | Medium / High | Capture typed, safe projections at execution. Test missing projections and prove they block before adding the rule to the default suite. |
| Hashes are mistaken for proof of origin | Medium / High | Explain the unkeyed digest boundary. Use decisions produced by trusted CI and require a reviewed synthetic fixture baseline. |
| Replay changes across parser or evaluator versions | Medium / High | Version the format, trace and engine independently. Pin JCS vectors and negative cases. Ship a runnable matching version for unsupported reports. |
| Database lock, retries or crash produce ambiguous run state | Medium / High | Reserve a single slot, finalize atomically, recover abandoned runs and test idempotency during finalization. Revisit PostgreSQL with measured concurrency need. |
| Public planning repository precedes application delivery | Medium / Medium | Publish a clear project status, keep setup commands identified as planned, and mark tests and release evidence pending until exercised. |
| Worker isolation or cancellation varies across hosts | Medium / High | Require bounded IPC and parent termination tests on supported hosts. Keep P0 limited to trusted fixtures. |
| Artifact terms restrict benchmark sharing or release distribution | Medium / High | Review exact weights, source data, image layers and lockfile inventories before use or redistribution. |
