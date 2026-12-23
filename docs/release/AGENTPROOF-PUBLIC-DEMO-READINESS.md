# Public demo readiness

**The website is not live. Deployment status: NOT DEPLOYED, waiting for the owner's separate authorization.**

23 December 2026 · branch `codex/hosted-demo` · [draft PR #16](https://github.com/Ankit-builds1/agentproof-ai/pull/16)

**Newer route:** the [static demo](static-demo.md) shows the same sections without sending a container to Render. This report describes the container version.

This report covers the read-only demo only. It does not clear container images or a GitHub Release, and it is not licensing clearance. The professional licensing review is still **MISSING**.

## Sections

VERIFIED means that the section worked in the packaged demo container and in GitHub's container check. Nothing has been checked on Render yet.

| Section | Route | What a visitor can do | Status |
| --- | --- | --- | --- |
| A. Overview | `/` | Read what the platform does, see the totals, the pass and blocked split, recent executions, verification status and platform health | VERIFIED |
| B. Run history | `/runs`, `/runs/<id>` | Open Reference (100%, passed) and Faulty (79.41%, blocked) and read their recorded details | VERIFIED |
| C. Trace Explorer | `/trace` | Read all 68 Faulty or 63 Reference events, filter them and open the event behind each evidence link | VERIFIED |
| D. Findings and evidence | `/findings` | See why Faulty was blocked, what each of the 34 checks found and which events support it | VERIFIED |
| E. Comparison | `/compare` | See score, passed and failed checks, and the seven checks with a different result, with evidence from both runs | VERIFIED |
| F. Reports and replay | `/reports` | Inspect the Faulty sample report, its integrity status, digests and recorded decision, and read how offline replay works | VERIFIED |
| G. Licences and notices | `/licences`, `/third-party-notices.txt` | Read the project licence, the components sent to the browser and the full notices | VERIFIED |

`/connection` also shows the service checks in more detail. Unknown addresses and run IDs show a plain message.

Every value on these pages comes from the snapshot recorded during the build. The findings page adds one fixed sentence for each result code. A test compares those codes with the evaluator's source.

**Event times.** Trace events carry elapsed milliseconds within each case, not a clock time. The run itself has start and finish times. The Trace Explorer shows both.

## What changed for this report

- New pages: Findings and evidence, Licences and notices, and a proper "Page not found" page. The old one showed a white background inside the dark layout.
- The overview gained a description, verification status and platform health.
- The comparison opens on Reference and Faulty and starts with a short table of differences.
- Reports lists failed checks first and explains offline replay.
- The demo opens Trace Explorer and Findings on the blocked run.
- The site has a tab icon, which removes one browser error.

The API, the snapshot, the dependencies and the notice file did not change. The local product gains the two new pages and the difference table. rc4 is still frozen and does not contain any of this.

## Tests

Tested application commit: `4b22a51523a07b34819670a3514ec7fea2928f56`. Later commits change only tests, the acceptance script and documents, which are not part of the image.

| Check | Result |
| --- | --- |
| Python | 289 passed on Linux |
| Vitest | 139 passed |
| Playwright, local product | 10 passed |
| Playwright, packaged containers | 7 passed: 1 on the local container, 6 on the demo |
| Accessibility (axe, WCAG 2.1 A and AA) | No violations on any section at desktop or phone width |
| Layout | No sideways scrolling at 1440, 390 or 320 pixels |
| Browser console, page errors, failed requests | None on any section |
| Internal links | Every page link was followed, plus one evidence link on each page. All nine evidence links on the findings page open the right event |
| Container checks | Passed: read-only files, refused settings, clean stop, internal service hidden |
| Staged HTTPS at 0.1 CPU and 512 MB | All 12 pass/fail checks true. Ready in 16.2 s, slowest warm reply 0.5 s |
| Two restarts | Same runs, evidence and database each time. Writes refused after each one |

The first push of the acceptance change failed GitHub's Python check. Its test site lacked the new pages. The test was corrected and now also proves that a leak on a new page is caught.

### Security

| Check | Result |
| --- | --- |
| Image tested | `sha256:b850402a8e2a2379ba66bdcfd7113442286a2d21702b92b280fafe7181e13ddb`. Render builds its own, so its digest will differ |
| Known vulnerabilities and secrets in the image | 0 and 0, across 78 packages |
| Image files tried as web addresses | 24,206 requests. Only 47 public files were returned |
| POST, PUT, PATCH and DELETE | 612 attempts, all refused, with and without forged headers or a token |
| OPTIONS and TRACE | No change. TRACE returns an error page |
| Database and files after the probe | Unchanged. Non-root user, read-only file system |
| Owner token, database address or other credential | None in the environment. Startup refuses them |
| Code execution, uploads, report export | No working route. The server refuses them, not only the page |

## GitHub checks

All seven required checks passed at `894c4c6da4de16829d115dfd70236ad715304c56` in runs [51290789889](https://github.com/Ankit-builds1/agentproof-ai/actions/runs/51290789889) and [51290790113](https://github.com/Ankit-builds1/agentproof-ai/actions/runs/51290790113), with no skipped tests.

| Check | Result |
| --- | --- |
| Python quality | 289 passed |
| Windows fixture lifecycle | 95 passed |
| Dashboard quality | 139 Vitest and 10 Playwright passed |
| Dependency audit, Secret scan, Quality report | Passed |
| Container build and security | 7 browser tests, container checks and staged HTTPS passed. Ready in 17.6 s |

The commit that adds this report changes only documents.

A commit cannot contain its own hash, so the final head and its check results are listed in PR #16. Deploy only that commit.

## Render

| Setting | Value |
| --- | --- |
| Service | One Docker web service, `agentproof-demo` |
| Region and plan | Singapore, free |
| Branch | `codex/hosted-demo`, taken from the Blueprint |
| Automatic deploys, previews, Auto Sync | Off |
| Health check | `/api/connection` |
| Variable set by the Blueprint | `AGENTPROOF_MODE=demo` |
| Disk, database, secrets | None |

The default Docker target is the demo. The owner-enabled product cannot start on Render, because the startup program refuses that combination.

**Resources**

| Item | Measured or limit |
| --- | --- |
| Memory | About 91 MiB of 512 MiB |
| Image download size | 95.8 MB |
| First visit, compressed | About 260 KB |
| Visit to every page | About 350 KB, plus 212 KB if the full notices are opened |
| Included free bandwidth | 5 GB a month, about 14,000 full visits |
| Free hours | 750 a month, shared with the three existing free services |

The service sleeps after 15 idle minutes, so the first visitor then waits for a cold start. A tool that keeps it awake would use almost all of the shared hours and could stop the other free services.

On 23 December the workspace had only its three existing services, and no Blueprint for this project.

## Remaining limits

1. **Professional licensing review: MISSING.** Nobody qualified has approved this route.
2. **One open legal question.** Render builds and stores an image that contains GPL-2.0 programs. Whether that makes the owner a distributor to Render needs a lawyer. The [assessment](hosted-demo-assessment.md#open-legal-question) explains it. The matching source is ready if the answer is yes.
3. **No Render result exists.** Build time, cold start and the public address are unknown until deployment.
4. **Container images and the GitHub Release stay blocked.** The publication gate still reports BLOCKED for both images.

No licence problem specific to visitors was found. The browser files use MIT, ISC, Apache-2.0, 0BSD and OFL-1.1 code. A test checks the Licences page against the installed packages and the notice file.

## After authorization

1. Confirm that the head of PR #16 is the approved commit and that its seven checks pass.
2. Create the Blueprint from `codex/hosted-demo` with Auto Sync off. Stop if the plan shows a charge, more than one new service or a change to an existing one.
3. Approve the plan and record the deployment ID, commit and address.
4. Run the [twelve hosted checks](../launch/render.md#hosted-acceptance-after-deployment), restart the service and run them again.
5. Suspend the service if anything unsafe appears.
6. Add the address and results here. Until then, the website is not live.
