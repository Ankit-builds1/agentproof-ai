# Local dashboard foundation

AP-06.1 adds Overview and Connection to the local single-owner workspace. Both screens show the last connection check. Refresh repeats it. The quickstart explains how to record a trusted fixture with the [Python SDK](ap-05-local-api.md). The dashboard checks whether a run exists. It does not list runs or make release decisions.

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

## Connection contract

The Next.js App Router serves static pages with a shared client status provider. Tailwind and CSS variables define the layout and colors. Radix Dialog handles focus in the mobile drawer and quickstart. Fonts and icons ship locally. The browser requests only `GET /api/connection`, with no parameters, credentials or request body.

The server-only TypeScript client uses the [AP-05 contract](openapi.yaml) and the health responses implemented in [FastAPI](../src/agentproof/api/main.py).

| Fixed GET | Check |
| --- | --- |
| `/healthz` | HTTP 200 with status `ok` |
| `/readyz` | HTTP 200 with status `ready` |
| `/v1/runs?limit=1` | Authenticated HTTP 200 with a valid RunPage containing zero or one RunSummary |

A successful response includes only `status: "connected"` and the boolean `hasRuns`. A failed check returns a safe error code. The browser maps it to a fixed message, clears prior success and marks the checks unverified. An empty state requires a successful empty result. Connected describes API access from the server. It is not an individual user login or a guarantee that evidence is valid.

## Security boundary

- The approved [local trust model](security-architecture.md) assumes a trusted machine, local processes, API and browser. Both services bind to loopback. Anyone with local access to the web service can see connection and run-presence information. Do not publish, tunnel or share this service.
- The route validates Host, explicit Origin and Fetch Metadata. It grants no cross-origin access. The API bearer stays in server memory and is attached only to the protected request. The dashboard accepts no caller-selected upstream URL, method, headers, cookies or query parameters. It never follows redirects or protocol upgrades.
- One five-second deadline covers the three requests. Each response has an 8 KiB header limit and 16 KiB body limit. The client rejects invalid UTF-8, ambiguous JSON, unexpected schemas and unsuccessful statuses. The browser stops waiting after eight seconds. Responses are not cached.
- There is no browser API for registration, fixture execution, report uploads, inspection or replay. The existing Python domain retains all evaluation and report logic. Do not use `NEXT_PUBLIC_*` for credentials or place tokens in browser storage.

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

Playwright captures the authenticated empty workspace in `frontend/test-results/overview.png` and `mobile.png`. These files are local and replaced on rerun. Use `npm run start` with the configured environment to serve the built app on loopback instead of the development server. Stop the development server first.

The [quality workflow](../.github/workflows/quality.yml) runs the dashboard job separately from the four required repository checks. Browser coverage currently targets Chromium. No public deployment or multi-user authentication has been tested.
