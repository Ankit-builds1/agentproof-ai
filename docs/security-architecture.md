# Security and privacy architecture

## Trust boundaries

```mermaid
flowchart LR
    Browser[Trusted local browser] --> Web[Same-origin loopback read proxy]
    SDK[Local SDK or CLI] -->|Owner bearer| API[Loopback API]
    Web -->|Server-side bearer| API
    API --> Registry[Fixed trusted adapters and fixture tools]
    Registry --> Projector[Schema allowlist and redaction]
    Projector --> DB[(Local retained runs)]
    DB --> Export[Safe portable export]
    Import[Untrusted report bytes] --> Codec[Bounded passive decoder]
    Codec --> Eval[Network-free evaluator]
```

| Boundary | Control |
| --- | --- |
| Browser and HTTP | P0 trusts users and processes with access to the local loopback web service. Use it only in the owner's local environment with synthetic data. Forward only allowlisted GET routes from Next.js with a server-side credential. Verify hosts, reject explicitly cross-origin requests to the proxy, disable broad CORS, validate IDs and cap body size. Direct API access to catalog, runs and downloads requires the owner bearer. Refuse API startup without a configured token. |
| Agent execution | Run trusted installed adapters and simulated tools in a supervised subprocess with bounded IPC, a minimal environment and a parent deadline. Deny request-driven imports, commands and external tool URLs. The subprocess is a lifecycle boundary for trusted code. A public service may serve curated read-only results. A separate isolation design is required before exposing agent execution. |
| Recorder | Validate and allowlist at capture. Record identifiers, booleans and bounded counters for policy-critical checks. Do not capture chain-of-thought, raw prompts, raw tool results, secrets or personal data. Project and sanitize messages displayed in a trace. |
| Report import and export | Use version and size limits, schema validation and exact digests. Prevent replay from opening links, reading referenced paths or rendering raw HTML. Keep diagnostics bounded and redact exports independently of access authorization. |
| Persistence | Use database bindings, SQLite local volume permissions and owner-only access. Expire retained runs by policy. Document local backup, purge and shared-artifact limits. Tokens come from local env or a secret store. Blank examples stay blank. |
| CI and releases | Use least-privileged workflow permissions and pinned actions. Do not give untrusted PR jobs secrets, write scopes or release access. Scan source, dependencies and release artifacts. Keep report publication curated and review CI evidence before linking it publicly. |

Initial limits are 64 KiB for registration/control JSON requests, 16 KiB for normalized agent configuration, and the report limits defined in the report contract. Replay never needs a public endpoint. Shared reports are portable evidence and may be edited by holders, so release policy consumes decisions made in a trusted CI job. [GitHub Actions secure use](https://docs.github.com/en/actions/reference/security/secure-use)
