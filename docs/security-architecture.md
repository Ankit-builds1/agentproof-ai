# Security and privacy architecture

## Trust boundaries

```mermaid
flowchart LR
    Browser[Trusted local browser] --> Web[Same-origin loopback dashboard]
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
| Browser and HTTP | P0 trusts users and processes with access to the local loopback web service. Use it only in the owner's local environment with synthetic data. Next.js makes allowlisted GET requests and one controlled fixture submission with a server-side credential. Verify hosts, reject explicitly cross-origin requests to the proxy, disable broad CORS, validate IDs and cap body size. Direct API access to catalog, runs and downloads requires the owner bearer. Refuse API startup without a configured token. |
| Agent execution | Run trusted installed adapters and simulated tools in a supervised subprocess with bounded IPC, a minimal environment and a parent deadline. Deny request-driven imports, commands and external tool URLs. The subprocess is a lifecycle boundary for trusted code. A public service may serve curated read-only results. A separate isolation design is required before exposing agent execution. |
| Recorder | Validate and allowlist at capture. Record identifiers, booleans and bounded counters for policy-critical checks. Do not capture chain-of-thought, raw prompts, raw tool results, secrets or personal data. Project and sanitize messages displayed in a trace. |
| Report import and export | Use version and size limits, schema validation and exact digests. Prevent replay from opening links, reading referenced paths or rendering raw HTML. Keep diagnostics bounded and redact exports independently of access authorization. |
| Persistence | Use database bindings, SQLite local volume permissions and owner-only access. Expire retained runs by policy. Document local backup, purge and shared-artifact limits. Tokens come from local env or a secret store. Blank examples stay blank. |
| CI and releases | Use least-privileged workflow permissions and pinned actions. Do not give untrusted PR jobs secrets, write scopes or release access. Scan source, dependencies and release artifacts. Keep report publication curated and review CI evidence before linking it publicly. |

## Dashboard evidence and replay

The dashboard trusts the local owner, browser, installed API and machine. Do not publish or tunnel either listener. The server adds the bearer only to fixed protected paths on numeric loopback. No browser cookie, caller authorization, file path or report filename is forwarded. The evidence projection uses the stored trace validator and excludes answer claims, arguments and adapter configuration. The downloadable package has a separate boundary restricted to the exact synthetic fixture manifests.

Both report POST routes require matching HTTP loopback Origin and Host, same-origin Fetch Metadata, an action header matching the operation, and uncompressed JSON. They bound the body while reading and pass the original bytes to the AP-05 verifier. Its replay slot, contract validation, snapshot checks and shared evaluator remain authoritative. The dashboard selects display fields only after verification and checks the returned decision against the uploaded decision. Imported content is held in memory without a database write, filesystem extraction or fixture execution. A digest cannot establish the origin of a report.

## Integration review boundaries

| Boundary | Required behavior |
| --- | --- |
| Browser and Next.js | Keep the owner token in server-only code. Check the production output with a disposable token marker and check browser requests for leaked authorization. Return fixed errors without backend bodies, paths or header values. |
| Destination | Pin the upstream to a trusted literal IPv4 loopback address and port. Build paths from fixed operations and validated identifiers. Reject arbitrary destinations, redirects and protocol upgrades. Treat a hostile local process or replaced listener as outside this trust model. |
| Browser writes | Validate Host, Origin, Fetch Metadata and the action header before accepting a request. Restrict submissions to packaged profiles with server-resolved pins and durable request keys. CORS alone cannot authorize a write. |
| Stored results | Check manifest, trace and decision integrity plus finding references before returning a decision or counting a verdict. Expose only the projected fields to investigation views. Reject broken links even when the decision digest matches its bytes. |
| Portable data | Bound report uploads to 16 MiB and the body read to 15 seconds. Never interpret uploaded strings as paths or executable instructions. Python verifies the original bytes and reruns the evaluator. Only then does the proxy compare the result against the embedded decision, treating integer `-0` as zero. |

The [integration record](../codex-evidence/03-build/ap-06-6/README.md) covers the local product. Public access requires the [separate demonstration design](deployment-strategy.md) and a production review.

## Dashboard submission

The browser must send a matching HTTP loopback Origin, `Sec-Fetch-Site: same-origin`, `X-AgentProof-Action: submit` and `Content-Type: application/json`. The proxy accepts only a UUID request key and a reference or faulty fixture name. It rejects extra fields, duplicate JSON members, compressed requests and bodies over 256 bytes. The UI confirmation prevents accidental clicks. Server-side checks apply independently of the UI.

Python resolves the packaged revisions and compares the registered manifest with the exact installed fixture. Next.js submits only those IDs and the request key to the existing owner API. The durable reservation handles retries and conflicting key reuse. No arbitrary fixture paths, code, adapter arguments or custom registry IDs cross this boundary. These checks constrain browser requests. Local processes can supply their own headers, so do not expose this dashboard on a shared host or public interface.

The API limits registration/control JSON requests to 32 KiB and normalized agent configuration to 16 KiB. Replay uses the report contract limits. Shared reports are portable evidence and may be edited by holders, so release policy consumes decisions made in a trusted CI job. [GitHub Actions secure use](https://docs.github.com/en/actions/reference/security/secure-use)
