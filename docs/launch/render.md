# Read-only Render demo

**This guide covers the container version, which has not been deployed.** The public demo is a [static site](../release/static-demo.md) with its own [live checks](../release/AGENTPROOF-LIVE-VERIFICATION.md). Do not create or sync a Blueprint until the owner approves deployment of a specific commit after reading the [hosted demo assessment](../release/hosted-demo-assessment.md). Use [local Compose](../ap-08-release.md#install-and-run-locally) for execution, private history, report import, export and replay.

## Service and data flow

The [Blueprint](../../render.yaml) defines one free Docker web service, `agentproof-demo`, built from the Blueprint's own branch in the Singapore region with context `.` and `./Dockerfile`. Preview deployments are off. A service's [region cannot be changed later](https://render.com/docs/regions), so confirm it before approval. The [final stage](../../Dockerfile) is `demo`. Leave the target, build and start commands unset. The image runs `python -m release.start demo` as UID and GID 10001. Never select the `local` target on Render.

1. During the build, [the seeder](../../release/seed.py) runs both packaged fixtures with networking disabled, a temporary database and a fresh in-memory credential. It checks the [decision pins](../../ci/controls.py) and reproduces the Faulty report digest. Only eight response records enter the snapshot. Run IDs can change between builds. The final demo excludes the owner application, fixture runner, full report and private database.
2. At startup, [the supervisor](../../release/start.py) validates configuration and starts [the read-only API](../../release/demo_api.py) on `127.0.0.1:8000`. The API checks the snapshot SHA-256 against its packaged sidecar and runs SQLite integrity checks. The sidecar detects damage. Trust in both files depends on the reviewed build. Both files are root-owned with mode `0444`. SQLite uses `mode=ro&immutable=1`, `query_only=ON` and `trusted_schema=OFF`. No migrations or persistent disk are needed.
3. The supervisor polls internal `/readyz` with a 180-second startup deadline before starting standalone Next.js on `0.0.0.0:$PORT`. Render terminates HTTPS and routes traffic to this [single public HTTP listener](https://render.com/docs/web-services). FastAPI accepts only GET requests for its exact loopback Host, with no request body. It looks up fixed path keys using bound parameters. It has no registration, execution, upload, replay, owner management or general forwarding handler.
4. The [page guard](../../frontend/proxy.ts) restricts demo pages to GET and HEAD. [API handlers](../../frontend/lib/server/boundary.ts) deny demo submissions, inspections and replays before reading their bodies. Data reads accept the assigned host or local loopback, check the matching HTTPS origin for the hosted name when supplied and reject cross-site Fetch Metadata. Loopback testing uses HTTP. Treat all displayed data as public. These checks provide no user authentication. The [server client](../../frontend/lib/server/backend.ts) selects permitted read paths on fixed IPv4 loopback, sends no owner token and follows no redirects. The demo disables Next.js image optimization.
5. Render should probe `GET /api/connection`. Require HTTP 200 and `{"status":"connected","hasRuns":true}`. This uncached route checks internal `/healthz`, sample availability via `/readyz` and a one-item run page. Docker's local health check uses the same route. [Render's probe](https://render.com/docs/health-checks) accepts 2xx or 3xx within five seconds. The application shares five seconds across upstream calls, so measure actual end-to-end latency and watch for timeouts.
6. An unexpected child exit fails the container. On SIGTERM or SIGINT the supervisor stops Next.js first, then FastAPI, allowing each ten seconds before forced termination. Retain the [default 30-second shutdown window](https://render.com/docs/deploys).

## Environment matrix

Set only `AGENTPROOF_MODE` in the Blueprint. [Render supplies platform variables](https://render.com/docs/environment-variables). The supervisor constructs a small child environment and leaves out provider secrets and proxy settings. [Render Docker builds](https://render.com/docs/docker) can also receive service variables as build arguments. Keep credentials out of the service, environment groups, secret files and build context.

| Variable | Required value or action | Purpose and consumer | Sensitive |
| --- | --- | --- | --- |
| `AGENTPROOF_MODE` | Required literal `demo` | Blueprint and Docker build select the demo. Supervisor and API enforce it at runtime. | No |
| `RENDER` | Platform supplies `true` on Render. Omit locally. | Supervisor requires the managed configuration when present. | No |
| `PORT` | Required on Render. Decimal 1024–65535 without leading zeros, excluding 8000, 18012, 18013 and 19099. Local demo default 10000. | Supervisor selects the Next.js listener and Docker probe port. | No |
| `RENDER_EXTERNAL_HOSTNAME` | Required on Render. One lowercase DNS label of 1–63 letters, digits or internal hyphens followed by `.onrender.com`. No scheme or port. Optional locally. | Supervisor validates it and Next.js checks the hosted request Host. | No |
| `RENDER_GIT_COMMIT` | Platform metadata. Optional for application startup. Full Git SHA. | Operator compares the deployment revision against approval. | No |
| `HOSTNAME` | Supervisor sets `0.0.0.0`. | Next.js bind address. | No |
| `AGENTPROOF_CONTAINER` | Build sets `1`. | Next.js emits standalone output. | No |
| `AGENTPROOF_VIEW` | Next.js derives `demo` at build time. | Public and server bundles select the read-only interface. | No |
| `NODE_ENV` | Image and supervisor set `production`. | Node production runtime. | No |
| `NEXT_TELEMETRY_DISABLED` | Image and supervisor set `1`. | Next.js build and runtime disable telemetry. | No |
| `PATH` | Image supplies a colon-separated search path with `/srv/.venv/bin` first. | Supervisor and children locate executables. | No |
| `PYTHONDONTWRITEBYTECODE` | Image sets `1`. | Python avoids writing bytecode. | No |
| `PYTHONUNBUFFERED` | Image sets `1`. | Python flushes output promptly. | No |
| `UV_PYTHON_DOWNLOADS` | Build sets `never`. | uv uses the image interpreter. | No |
| `UV_NO_CACHE` | Build sets `1`. | uv avoids a persistent build cache. | No |
| `AGENTPROOF_API_TOKEN` | Forbidden, even empty. | Local owner bearer credential only. Demo supervisor rejects it. | Yes |
| `AGENTPROOF_DATABASE_URL` | Forbidden, even empty. | Local storage URL only. Demo supervisor rejects it. | Yes |
| `AGENTPROOF_BASE_URL` | Forbidden, even empty. | Native client origin only. Demo supervisor rejects it. | Potentially |
| `AGENTPROOF_PORT` | Omit. Optional decimal host port for local Compose only. | Compose host mapping. No Render consumer. | No |
| `NEXT_PUBLIC_*` | No values required. Never supply secrets. | Next.js can inline values into browser code. | Public by design |

The supervisor exits on missing or mismatched mode, invalid ports or malformed supplied hostnames. If `RENDER` is set, startup requires `RENDER=true`, the demo image, `PORT` and `RENDER_EXTERNAL_HOSTNAME`. Without the Render marker and hostname, a local demo can start but hosted data requests fail the Host check.

## Local validation before approval

From the repository root, follow the [demo build and schema checks](../ap-08-release.md#test-the-render-image-locally). Validate the actual file against [Render's JSON schema](https://render.com/schema/render.yaml.json) and compare settings with the [Blueprint specification](https://render.com/docs/blueprint-spec). The [container workflow](../../.github/workflows/containers.yml) exercises the [browser flow](../../frontend/release/demo.spec.ts), [HTTP and lifecycle checks](../../release/verify.py) and [in-container tests](../../release/inside.py). The last test attempts a write after disabling SQLite's query-only flag and requires `SQLITE_READONLY`.

See the [launch evidence](../../codex-evidence/07-ship/launch.md) for actual outcomes. A local 512 MiB memory limit tests a runtime budget. It cannot establish hosted build capacity, CPU headroom or available quotas. Neither schema validation nor local Host-header simulation exercises Render's ingress.

## Dashboard actions after separate approval

- Create the Blueprint from the approved branch with Auto Sync off. Do not use `main` until the [remaining work](../release/merge-plan.md#remaining-work) is merged, because its image lacks the operating system and Python notices.
- Check the hours left this month. [All free services in a workspace share 750 hours](https://render.com/docs/free), and Render suspends them all when the hours run out.
- Record the image digest that Render builds. It will differ from rc4, because Render builds from source.

- Confirm the intended workspace, repository, approved commit SHA, free plan availability, build minutes, instance memory, CPU and bandwidth allowance. Stop if a charge, additional permission, resource adoption or different revision is proposed. Review the plan for one web service only, with no disk, database, extra environment groups or preview deployments.
- Applying a Blueprint can start its first deployment. Keep service `autoDeployTrigger: "off"` and separately set [Blueprint Auto Sync to No](https://render.com/docs/infrastructure-as-code#disabling-automatic-sync). Confirm both settings in the dashboard. Leave the service on its assigned hostname. A verified custom domain can change the probe Host and cause rejection.
- Confirm the actual deployed SHA, image build result, public port, health path and process startup. Inspect resource use and restart events. The [free service](https://render.com/docs/free) can sleep after 15 idle minutes and lose filesystem changes. Allow for a cold start and verify the packaged snapshot returns unchanged on wake.

## Hosted acceptance after deployment

All checks below are pending for the container version. Use only the approved service's assigned HTTPS origin, a clean browser profile and synthetic requests. Never send a local token, real report or private trace. Record the revision, UTC time, status codes, decision digests and sanitized observations. Keep raw headers, payloads and network captures out of evidence.

| Check | Action and expected result |
| --- | --- |
| 1. HTTPS | Verify a valid certificate, HTTP redirection to the same host and no mixed content. |
| 2. Overview | Open the dashboard on desktop and mobile. Confirm **Read-only demo**, connected status and no **New run** control. Open **Licences & Notices**, then **Third-party notices**, and check that `/third-party-notices.txt` returns the reviewed plain text. |
| 3. Synthetic history | `GET /api/runs` must return exactly Reference and Faulty. Check that both `/api/runs/<id>/evidence` responses are sealed and match the pinned decision digests. |
| 4. Comparison | Choose **Compare Runs**. It opens on Reference and Faulty. Expect Reference to pass at 100% and Faulty to block at 79.41% with seven nonpassing checks out of 34. |
| 5. Trace and findings | Open **Findings & Evidence** and expect seven failed checks. Follow an evidence link. Verify the matching event is selected and belongs to the synthetic run. |
| 6. Sample | In **Reports & Replay**, check **Faulty sample report** and **Integrity verified**. Match `GET /api/sample` to the Faulty decision digest. No file picker or execution control should appear. |
| 7. Execution denial | POST an empty JSON object to `/api/runs` with same-origin headers and `X-AgentProof-Action: submit`. Expect 405. Recheck the two run IDs and digests. |
| 8. Upload denial | POST an empty JSON object to `/api/reports/inspect` and `/api/reports/replay` with their respective action headers. Expect 405 for both. |
| 9. Other operations | Expect 403 for `GET /api/runs/<id>/report` and for a foreign Origin on `/api/connection`. Expect 405 for PUT, PATCH and DELETE on `/api/runs`. Agent registration must be absent. Recheck the unchanged history. |
| 10. Backend isolation | Confirm Render routes only the dashboard port and the same revision passed the loopback binding test. Direct public paths `/readyz`, `/openapi.json` and `/v1/runs` must expose no backend response. Confirm no public route to port 8000 in provider settings. |
| 11. Client data | Inspect loaded HTML, scripts, browser storage, request headers and success/error responses. Require same-origin data requests without owner authorization, no credentials, private data, local paths or internal errors. |
| 12. Monitoring | Observe healthy platform probes and independently check the exact 200 response above within five seconds while warm. Record cold-start delay separately. Check for timeouts, memory pressure and unexpected restarts. |

If a check fails, withhold public promotion and report the failed expectation. For unsafe exposure, suspend the service under the approved incident procedure. Restore only an owner-approved demo revision and repeat acceptance. Never substitute the local image.
