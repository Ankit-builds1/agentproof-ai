# Deployment strategy

AP-06.6 verifies the [local source installation](ap-06-foundation.md#local-development). This checkout has no application Dockerfile or Compose manifest. The two targets below are approved designs. Both still need packaging and verification. No public deployment was performed.

## Full product on one trusted machine

Package Next.js and one FastAPI worker with Docker Compose. Keep SQLite, its journal and the ownership lock together on a persistent local volume. Supply the owner bearer at runtime to the two server processes. Keep it out of image layers, build arguments, browser configuration and logs. Migrate the volume with Alembic before startup. Require readiness and authenticated access before admitting a fixture.

The current proxy accepts only literal HTTP IPv4 loopback with an explicit port. Separate containers normally have separate loopback interfaces. Design and test a shared network namespace or equivalent local arrangement before shipping. Verify both reachability and isolation from another host. Publishing a container port alone does not make a loopback-only service reachable through a container bridge. Keep host access on loopback and preserve the fixed destination and request checks.

Verify both packaged fixtures, trace inspection, exact finding links, comparison, report download, import and replay on a fresh volume. Repeat after restarting with the same volume. Check that overlapping workers cannot take ownership. Test backup and recovery on disposable data before recommending upgrades.

## Public synthetic demonstration on Render

The proposed Docker image serves a reviewed, immutable projection of synthetic results. Exclude the owner's database, credentials, private traces, execution worker and owner API. Build from an explicit dataset allowlist. Verify the projection against the recorded decisions before packaging. Label the data as a recorded example.

Enforce read-only access in the server. Allow only fixed display resources and the required read methods. Deny unknown routes and methods by default. Omit fixture submission, arbitrary uploads, report processing, registry writes and forwarding to an owner environment. Withhold write controls in the UI as well. The demo must fail closed if its synthetic dataset or read-only configuration is missing.

Public hosting belongs to AP-08. Require a separate production security assessment, tests of direct requests independent of the UI, an image and data review, and explicit publication approval. Never tunnel the local product or reuse its secrets for the demo.

See the [automation plan](deployment-automation.md) and [release checklist](verification.md#release-readiness).
