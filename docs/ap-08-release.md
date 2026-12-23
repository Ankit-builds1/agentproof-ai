# AgentProof AI v1.0.0 candidate

## Release notes

The local product packages the dashboard, API, Python supervisor, release gate and report replay in one Linux container. The default Docker build produces a separate read-only demo for Render. Neither image needs a provider key, model download or hosted database.

The supported agents are the two packaged synthetic support fixtures. Reference scores 100% and passes. Faulty scores 79.41% and blocks on seven of 34 checks. These are regression controls for one versioned suite. They do not estimate performance on customer data. See the [verification record](../codex-evidence/07-ship/ap-08.md).

## Install and run locally

Use Docker Engine with Linux containers, BuildKit and the Compose v2 command or newer. The verified platform is Linux x86-64. Use a reviewed checkout of this branch until there is an approved release tag. Open a terminal at the repository root. The first build downloads locked packages and pinned images. No local Python, Node, database, environment file or login is required for the product.

```sh
docker compose config -q
docker compose up --build
```

Open [the dashboard](http://127.0.0.1:3000). Wait for **Connected**. In another terminal, check `docker compose ps` or open [the connection probe](http://127.0.0.1:3000/api/connection). This checks API health, storage readiness and authenticated run access. The API has no published port. For direct SDK access use the [native installation](ap-05-local-api.md) with separate storage.

1. Choose **New run**. Confirm Reference, then run Faulty after the first run finishes.
2. Open Faulty and **Explore trace**. Select a non-passing finding to focus its recorded event. Expand **Revisions & digests**.
3. Select **Compare Runs** and **Reference vs Faulty**. Compare policy checks, tool activity, scores and event references.
4. Open the Faulty report and download it. Load the saved file in **Reports**. Check the integrity result, then select **Replay offline**. The reproduced decision must remain blocked with the recorded digest. Replay uses the local verifier and recorded events. It does not invoke an agent.
5. Run `docker compose restart`. After readiness, check that the two run IDs, scores and digests are unchanged.

Press Ctrl+C or use `docker compose down` to stop. Keep the same Compose project name and directory to reuse the named history volume. Never use `down --volumes` on a history you want to retain. The app applies Alembic migrations under an exclusive lock on startup. Keep a protected offline copy of the whole stopped volume before changing versions. Restore into a separate volume with its matching image before trusting a backup. Automated backup, schema rollback and multi-host operation are outside this release.

## Configuration

| Variable | Where | Meaning |
| --- | --- | --- |
| `AGENTPROOF_PORT` | Compose interpolation | Optional host port, default 3000. Set an available port such as 3300 in a local .env file. Only IPv4 loopback is published. |
| `AGENTPROOF_MODE` | Compose or Blueprint | Required. The local target requires `local`. The default demo target requires `demo`. Mismatches abort. |
| `PORT` | Demo runtime | Render supplies the dashboard port, default 10000. The supervisor accepts 1024–65535 except 8000, 18012, 18013 and 19099. Local container port is fixed at 3000. |
| `RENDER_EXTERNAL_HOSTNAME` | Render runtime | Platform-assigned onrender.com hostname. The server checks the exact host and HTTPS origin when supplied. Custom domains require a separate review. |
| `AGENTPROOF_API_TOKEN` | Server children only | Generated each local boot. Compose does not forward a host token. Do not set in the demo. |
| `AGENTPROOF_DATABASE_URL` | Local API and migration | Fixed at `sqlite:////data/agentproof.sqlite3`. Never supplied to the dashboard. |
| `AGENTPROOF_BASE_URL` | Native source only | Container clients use literal IPv4 loopback port 8000. Demo rejects a runtime override. |

The [.env example](../.env.example) also lists optional native settings. Keep native credentials outside Git. The non-secret build settings `AGENTPROOF_CONTAINER` and `AGENTPROOF_VIEW` control standalone output and the compiled interface. Do not pass secrets through build arguments or public frontend variables.

## Test the Render image locally

```sh
docker build -t agentproof-demo:review .
docker run --rm --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges -e AGENTPROOF_MODE=demo -e PORT=10000 -p 127.0.0.1:10000:10000 agentproof-demo:review
```

Open [the recorded demo](http://127.0.0.1:10000). Browse both runs, follow trace evidence, compare decisions and inspect the verified Faulty sample. The demo has no owner service, submission, uploaded reports, export or live replay. The local product supplies those controls. [Isolation and snapshot generation](deployment-strategy.md)

## Render handoff

The [Blueprint](../render.yaml) targets a Docker web service with the repository root as context, the final demo stage, manual deploys, the free plan and `/api/connection` for health checks. No database, disk or secrets are needed. Render supplies the hostname, port and HTTPS termination. The process listens on 0.0.0.0 only for Next.js. See [Render web services](https://render.com/docs/web-services) and the [Blueprint specification](https://render.com/docs/blueprint-spec).

Validate locally from a checkout with uv and network access.

```sh
uv run --locked python -c "import json,jsonschema,yaml,urllib.request; jsonschema.validate(yaml.safe_load(open('render.yaml')),json.load(urllib.request.urlopen('https://render.com/schema/render.yaml.json',timeout=20)))"
```

This section covers the container demo, which has not been deployed. The [live demo](release/AGENTPROOF-LIVE-VERIFICATION.md) is a static site.

Schema validation does not reserve a service, test plan eligibility or prove live proxy behavior. Creating a Blueprint can initiate an initial deployment even with automatic updates disabled. Wait for explicit deployment approval before creating anything. Confirm the reviewed main commit, image inventories, free-plan availability and hostname. Stop if payment or extra permissions are requested. After approved deployment, verify health, mobile and desktop browsing, both sample digests, rejection of writes and the absence of an external API. Suspend a failing service or roll back to an approved demo revision.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Port in use | Set a different host port and recreate the service. Never publish port 8000. |
| Startup exits | Check mode, port, available disk, volume ownership for UID 10001 and an existing owner. Stop the competing instance safely. Do not delete lock files or history. |
| Disconnected | Check `docker compose ps` and `docker compose logs --tail 40 agentproof` locally. Use the exact loopback address. Keep credentials and private diagnostics out of issues. |
| Empty history after moving | Check the previous project name with `docker compose ls -a` and inspect volume names. Stop before switching projects. |
| Package unavailable | Recheck registry access and pinned Alpine revisions. Review and rescan any replacement. A clean build needs available mirrors. |
| Demo probe rejected | Check the assigned hostname, HTTPS origin, port and mode. A local test is not a hosted deployment. |

## Release decision

Propose an annotated `v1.0.0` tag only on the approved, merged and verified main commit. Confirm all protected jobs, the quality report, the container workflow, license inventory, [release checklist](verification.md#release-readiness) and independent reviews first. Record image digests from that candidate and review third-party notices before distributing images. Get separate owner approval for tagging, publication and public deployment. No workflow here publishes images or changes protection.
