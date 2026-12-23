# Deployment strategy

The [v1.0.0 candidate guide](ap-08-release.md) covers installation, configuration, troubleshooting and approval gates. The images have different entry points, compiled views and runtime files. Changing an environment variable cannot turn the demo into a local product.

## Full product on one trusted machine

Use [Compose](../compose.yaml) on a single-owner computer with a trusted browser, Docker host and local network namespace. Next.js listens inside the container on port 3000. Docker publishes that port only on host IPv4 loopback. Do not attach untrusted peer containers, forward ports, create tunnels or expose the local dashboard over a LAN. A local process able to send requests as the browser is inside the trust boundary. There is no multi-user sign-in or tenant isolation.

The [supervisor](../release/start.py) locks the named volume, migrates SQLite, generates a new owner token in memory, starts one FastAPI worker on 127.0.0.1:8000 and waits for readiness before starting Next. The services share loopback. The token is available only in the child environments and is never a build input, Compose variable, browser credential or command-line argument. Host administrators and processes with equal privileges must be trusted. The API retains its owner checks. The dashboard retains its allowlisted routes, host and origin checks, same-origin action headers, input limits and fixed destination. Never publish port 8000.

The root filesystem is read-only under Compose. The non-root UID can write to /data and a bounded temporary filesystem. Compose drops capabilities, disables privilege escalation and runs an init process. The supervisor stops the dashboard before the API, waits up to ten seconds per child and propagates unexpected exits as failure. Startup fails on an invalid mode, denied storage lock or migration failure. A stopped instance leaves the volume intact. The database, its journal and locks belong together.

## Public synthetic demonstration on Render

The [Dockerfile](../Dockerfile) defaults to the demo. During the network-disabled seed step, [the builder](../release/seed.py) runs Alembic in a temporary directory, executes both packaged fixtures through the real API and checks sealed decisions against [the reviewed controls](../ci/controls.py). It replays the Faulty report and compares both digests. It stores eight public response bodies in a new SQLite file, including projected evidence and a verified sample inspection. The build does not copy the source database, raw report, execution package, migration scripts or owner API into the final demo.

The root-owned snapshot has mode 0444. The [read-only service](../release/demo_api.py) checks its SHA-256 sidecar and SQLite integrity at boot. The checksum detects corruption. Trust in the image still depends on source review and build provenance. Each read uses immutable read-only SQLite with query-only mode and a bound path parameter. The service only accepts fixed GET resources on numeric loopback. There is no owner credential, external database, browser-selected upstream or upload handler in the service.

Next serves the compiled demo UI. Server guards deny submission and report processing before reading the body. The backend client independently rejects other paths, request bodies and owner operations. The server admits only loopback probes and the assigned Render host for data access. It does not trust forwarded headers for authority. Demo visitors see identical synthetic records. IDs and timestamps change across fresh builds. Decision digests must remain stable.

Render hosts the [static demo](release/static-demo.md), which has no server. It is only a proposed host for the container described here. Before deploying the container, review final image inventories and data, approve the exact revision, then verify live TLS, proxy behavior, health checks and method restrictions. Never reuse local storage or credentials. [Automation](deployment-automation.md) · [Release checklist](verification.md#release-readiness)
