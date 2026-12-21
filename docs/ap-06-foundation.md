# Local dashboard and evidence investigation

The [Python SDK](ap-05-local-api.md) and dashboard use the same local supervisor and release evaluator. AP-06.3 through AP-06.5 add evidence inspection, comparison and portable report replay.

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
4. Under **Runs**, search for a full or partial ID, agent, suite, policy or revision. Search, status and verdict filters and oldest/newest sorting apply to the current five-record page. Next and Previous follow creation time and ID in descending order. Each page has a fresh database snapshot. Refresh restarts at the newest page. Open a row to see its full ID, timestamps, revisions, result and investigation links.

The overview counts all executions. Percentages use all executions as their denominator. Records without a decision appear separately from explicit incomplete verdicts. Up to 200 records, the service checks stored manifests, traces and decisions in one snapshot before returning global verdict counts. Above that limit it shows the exact execution total and withholds verdict aggregates. It never substitutes visible page counts. A failed integrity check makes the affected read unavailable. See the [API contract](interfaces.md#dashboard-totals).

If submission times out, retry in the same dialog. Retry uses the original request key. Closing and reopening the dialog on the same mounted page retains the failed request. Discarding the request, navigating away or reloading can lose that key. Check Runs before confirming a new request, since the original might already be executing.

## Investigating a release

1. Record Reference and Faulty in turn. In **Runs**, open a run and select **Explore trace**. Search a case, tool or check. Choose a finding or event reference to clear filters, move to its page and focus the exact event. The timeline preserves recorded order. A case ID and zero-based sequence identify each event. Elapsed milliseconds are local to a case. There is no event wall clock. The authorization filter operates on decisions, while tool outcomes show what happened next.
2. Open **Compare Runs** and choose two different IDs. The arrows page through older or newer runs. **Reference vs Faulty** searches the newest 50 records for both completed packaged profiles. It never submits either fixture. Compare findings, tool activity or the projected trace. Links open the corresponding run, case and sequence in Trace Explorer.
3. Use **Open report** for a supported failure, then **Download report**. The AP-04 file contains synthetic evidence. Store and share it deliberately. Passing runs, runs without a recorded trace or decision, and non-packaged revisions cannot be exported.
4. In **Reports**, select **Choose report** and supply a nonempty JSON file up to 16 MiB. **Verify report** already performs full Python replay before showing the original decision. **Replay offline** sends the same file to the local replay endpoint again to display both decisions, scores, findings, references and digests. Neither operation launches an agent. **Clear** releases the browser selection and results. The dashboard needs both local services. For service-free replay, use the [CLI](ap-04-portable-replay.md).

Comparison aligns checks by case, category, check ID and occurrence. Events align by case, type, tool or detector, resource and occurrence. Decisions and outcomes follow the corresponding attempt within each trace. Rows follow A with B-only rows appended. The view compares visible observations, without assigning a cause to a score difference. Identical projections can hide differences in omitted fields. Check the full trace digests. An unsealed prefix may stop before an expected action is recorded.

AP-04 omits the local run ID and execution timestamps. Inspection shows embedded revisions and event counts. A mismatch is an error and the API withholds an unverified decision. A reproducible incomplete result remains incomplete. The digest checks content integrity and cannot identify the author.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| No connection or owner access failed | Open Connection and refresh. Check the API process, the literal loopback URL and the port. For an authentication failure, set the same private token in both server environments and restart them. Never paste it into a browser or issue. |
| Runner unavailable | Confirm that the database URL matches the migrated file. Run `uv run --locked python -m alembic current` from the checkout root. Check for an existing worker before starting another. Preserve the database and its lock files. |
| Busy, interrupted or timed out | Inspect Runs before resubmitting. Retry an uncertain submission with the same key. Refresh details after the 75-second polling window. This window limits browser polling only. An abandoned execution has no release decision. |
| Missing run or evidence unavailable | Confirm the run ID and database. Preserve suspect data for investigation. A failed integrity check can also prevent totals from loading. Do not edit a digest or substitute a cached pass. |
| Import rejected | Use the original, uncompressed v1 export, at most 16 MiB. If verification or replay disagrees, keep the original for investigation and treat the result as unverified. |

## Limits of this installation

Use one trusted owner and one API worker. Trace Explorer pages the visible lists in groups of 20 while keeping a bounded projection in memory. Comparing two runs requires both projections. Long identifiers and digests wrap on narrow screens. In a narrow layout scroll below the timeline to reach findings. Use the report viewer for verified fields instead of opening arbitrary JSON as HTML. The browser checks use Chromium and simulated viewport sizes. See [integration evidence](../codex-evidence/03-build/ap-06-6/README.md).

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
- Evidence reads have a ten-second upstream deadline. Report uploads have a 15-second body deadline and require matching `inspect` or `replay` action headers. Report operations use a 30-second upstream deadline. The proxy caps successful evidence and report responses at 16 MiB. See the [route map](interfaces.md#dashboard-investigation) and [security model](security-architecture.md#dashboard-evidence-and-replay). Do not use `NEXT_PUBLIC_*` for credentials or place tokens in browser storage.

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

Playwright replaces local captures in `frontend/test-results/` on each run. To reproduce the two-run evidence set on a fresh database, run `npm run test:e2e -- -g "investigates two real runs"` after building. The full suite creates other runs first. To serve the built app yourself, stop the development server and use `npm run start` with the configured server environment.

The [quality workflow](../.github/workflows/quality.yml) runs the dashboard job separately from the four required repository checks. Browser coverage currently targets Chromium. No public deployment or multi-user authentication has been tested.
