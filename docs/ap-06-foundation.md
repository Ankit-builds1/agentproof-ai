# Local dashboard and runs explorer

AP-06.2 adds verified execution history and controlled fixture submission to the AP-06.1 workspace. The [Python SDK](ap-05-local-api.md) and dashboard use the same local supervisor and release evaluator.

## Local development

Use Python 3.12 and uv at the repository root. The frontend was tested with Node.js 24.14.0 and npm 11.15.0. Install from the committed lockfiles.

Set `AGENTPROOF_API_TOKEN` to the same strong, private bearer in the two server environments. Keep it out of command history and source control. For example, in PowerShell 7, run the following in each terminal and enter the same value at the hidden prompt.

```powershell
$env:AGENTPROOF_API_TOKEN = Read-Host -MaskInput "Local owner token"
```

Start the API from the repository root. Use the same optional `AGENTPROOF_DATABASE_URL` for migration and serving.

```sh
uv sync --locked
uv run --locked python -m alembic upgrade head
uv run --locked python -m agentproof.api.main
```

In the second terminal, start the dashboard from the same checkout.

```sh
cd frontend
npm ci
npm run dev
```

Open [the local workspace](http://127.0.0.1:3000). The frontend defaults to `AGENTPROOF_BASE_URL=http://127.0.0.1:8000`. Only an HTTP origin with the literal IPv4 loopback address and an explicit port from 1 through 65535 is accepted. Set this variable only for a trusted AP-05 listener. Restart the dashboard after changing its server environment.

## Using the dashboard

1. Open Overview. The connection indicator describes the last API check. Use Refresh to recheck or Connection to inspect health, readiness and owner access.
2. Select **New run**, choose **Reference** or **Faulty** and select **Confirm run**. Only these packaged synthetic profiles are available. Selecting an option does not execute it. The API admits one run at a time. A busy response means another execution owns the slot. There is no separate queue.
3. Run details opens after admission. The browser polls running records about every 1.2 seconds for up to 75 seconds. Refresh to resume. A completed execution can have a blocked or incomplete verdict. Failed or abandoned executions have no passing verdict. An em dash means no score is available.
4. Under **Runs**, search for a full or partial ID, agent, suite, policy or revision. Search, status and verdict filters and oldest/newest sorting apply to the current five-record page. Next and Previous follow creation time and ID in descending order. Each page has a fresh database snapshot. Refresh restarts at the newest page. Open a row to see the full ID, timestamps, revisions and result. Trace inspection is outside this increment.

The overview counts all executions. Percentages use all executions as their denominator. Records without a decision appear separately from explicit incomplete verdicts. Up to 200 records, the service checks stored manifests, traces and decisions in one snapshot before returning global verdict counts. Above that limit it shows the exact execution total and withholds verdict aggregates. It never substitutes visible page counts. A failed integrity check makes the affected read unavailable. See the [API contract](interfaces.md#dashboard-totals).

If submission times out, retry in the same dialog. Retry uses the original request key. Closing and reopening the dialog on the same mounted page retains the failed request. Discarding the request, navigating away or reloading can lose that key. Check Runs before confirming a new request, since the original might already be executing.

## Connection contract

The Next.js App Router shares a client status provider across pages. Tailwind and CSS variables define the layout and colors. Radix Dialog handles focus in the mobile drawer, quickstart and confirmation dialog. Fonts and icons ship locally. The browser requests `GET /api/connection` without parameters, credentials or a request body.

The server-only TypeScript client uses the [AP-05 contract](openapi.yaml) and the health responses implemented in [FastAPI](../src/agentproof/api/main.py).

| Fixed GET | Check |
| --- | --- |
| `/healthz` | HTTP 200 with status `ok` |
| `/readyz` | HTTP 200 with status `ready` |
| `/v1/runs?limit=1` | Authenticated HTTP 200 with a valid RunPage containing zero or one RunSummary |

A successful response includes only `status: "connected"` and the boolean `hasRuns`. A failed check returns a safe error code. The browser maps it to a fixed message, clears prior success and marks the checks unverified. An empty state requires a successful empty result. Connected describes API access from the server. It is not an individual user login or a guarantee that evidence is valid.

## Security boundary

- The [local trust model](security-architecture.md) assumes a trusted machine, local processes, API and browser. Both services bind to loopback. Anyone with local process access can read run summaries and initiate packaged fixture runs. The browser restrictions do not provide individual authentication. Do not publish, tunnel or share this service.
- The proxy validates Host, explicit Origin and Fetch Metadata. It grants no cross-origin access. The API bearer stays in server memory and is attached only to protected calls. The server constructs fixed destinations and methods, validates IDs and cursors, and never forwards browser cookies or credentials. It refuses redirects and protocol upgrades.
- One five-second deadline covers the three requests. Each response has an 8 KiB header limit and 16 KiB body limit. The client rejects invalid UTF-8, ambiguous JSON, unexpected schemas and unsuccessful statuses. The browser stops waiting after eight seconds. Responses are not cached.
- `GET /api/runs` and `GET /api/runs/{id}` return compact page and detail data. Page reads have a ten-second deadline. Detail reads have five seconds. The only write is `POST /api/runs`, which requires a matching Origin, same-origin Fetch Metadata, an explicit action header and at most 256 bytes of JSON within three seconds. The server resolves pin IDs and submits within a shared five-second budget. A terminal retry may return a decision, so the proxy bounds that upstream body to 256 KiB and sends only the run ID to the browser.
- There is no browser API for registration, report uploads, inspection or replay. The existing Python domain retains all evaluation and report logic. Do not use `NEXT_PUBLIC_*` for credentials or place tokens in browser storage.

## Verification and production build

From `frontend/`, run the following after installing the locked dependencies. No secret is needed at build time. Playwright creates its own temporary credential and migrated SQLite database, then starts the API on port 8210 and the production web server on 3210. Keep those ports free. On Linux CI the Chromium install also includes `--with-deps`.

```sh
npm audit --audit-level=high
npm run typecheck
npm test
npm run build
npx playwright install chromium
npm run test:e2e
```

Playwright captures the empty workspace and populated `runs-overview.png`, `runs-explorer.png` and `runs-mobile.png` in `frontend/test-results/`. These files are local and replaced on rerun. Use `npm run start` with the configured environment to serve the built app on loopback instead of the development server. Stop the development server first.

The [quality workflow](../.github/workflows/quality.yml) runs the dashboard job separately from the four required repository checks. Browser coverage currently targets Chromium. No public deployment or multi-user authentication has been tested.
