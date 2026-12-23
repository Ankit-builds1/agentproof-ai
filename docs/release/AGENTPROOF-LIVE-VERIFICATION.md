# AgentProof AI public demo: live verification

**The read-only demo is live at https://agentproof-demo.onrender.com.** Checked on 23 December 2026, 15:14 to 15:43 IST. The state check was repeated at 15:47 with the corrected probe.

This is a technical report, not legal clearance. The professional licensing review is still **MISSING**. No container image, release or tag was published.

## Deployment record

| Item | Value |
| --- | --- |
| Public address | https://agentproof-demo.onrender.com |
| Deployed commit | `388d638a974f138ef3e32c811ca8ce861a763a63` (branch `demo-site`) |
| Built from | `fd24246c182e2ac17f3cf0736b9d65979b990ced` (branch `codex/static-demo`, draft PR #17) |
| Render deployment | `dep-dclpfkc0916s73a3ss2g`, live at 15:13:52 IST |
| Render service | `srv-dclpfk40916s73a3sqmg`, type static site |
| Render build | `bld-dclpfkc0916s73a3ss30` |
| Render Blueprint | `exs-dclpfig473hc73f3e3lg`, Auto Sync off |
| Automatic deploys and previews | Off |

Render's build log has five steps: clone, check out the commit above, run `true`, upload, live. Nothing was installed.

The approved plan had one action: create this static site. It showed no charge, compute plan, database or disk.

## Results

| Check | Result |
| --- | --- |
| Files | All 104 match the approved hashes. Checked before the write attempts, after them, and again about 20 minutes later |
| Seven sections | All open with recorded data on desktop (1440 px) and phone (390 px) |
| Direct links | Each page opens with and without the final slash, and by its `index.html` address. No redirects are needed |
| Refresh | Every page reloads correctly |
| Unknown address | Status 404 and the site's own "Page not found" page |
| HTTPS | TLS 1.3, valid certificate. HTTP redirects to HTTPS |
| Security headers | Content-Security-Policy, Referrer-Policy and nosniff on every type of response tested, including the 404 page. Render adds Strict-Transport-Security |
| Third-party notices | The full file is served unchanged (1,043,280 bytes). The Licences page lists 44 entries |
| Sample data | Two synthetic runs: Reference 100% passed, Faulty 79.41% blocked |
| Backend and private files | 38 addresses tried, including API routes, `.env`, `.git`, `render.yaml`, databases and archives. None returned content |
| Private content | No credentials, personal paths, source maps or email addresses outside the notice file |
| Browser behaviour | Only requests to the site's own address. No cookies or stored data |

**Browser tests.** 23 tests ran against the live address: the 7 existing demo tests and 16 page tests. 20 passed first time and 3 passed on a retry. See "Connection errors" below.

## Write requests: the reply and the actual state

Render answers POST, PUT, PATCH and DELETE with status 200 and no content. **That reply is not evidence in either direction.** It does not mean that a write worked, and it does not mean that a write was refused. The conclusion below comes from reading the files again.

| State check | Attempts | Replies | Files afterwards |
| --- | --- | --- | --- |
| First check | 40 writes to 10 addresses | All 200, empty | All 104 unchanged. The new file did not exist. Unchanged again about 20 minutes later |
| Corrected probe | 28 writes to 5 existing and 8 new addresses | All 200, empty | All 104 unchanged. None of the 8 new files existed |

The corrected probe accepts a copy only if it is newer than the last write attempt. It took 118 seconds until that was true for all 104 files, so Render's five-minute cache did not hide a change. It retried 3 connections.

The first version of the probe treated only a refusal as correct and would have failed here for the wrong reason. The new [rule](static-demo.md#a-reply-is-not-a-change) and its tests cover a host that ignores writes, one that refuses them, one that refuses but still changes files, and one that hides a change behind old cached copies.

OPTIONS also gets an empty 200. TRACE is refused with 405.

## Connection errors on the test computer

Some downloads failed on the test computer with a decryption error and worked on retry. Unrelated sites failed in the same way over IPv4, so the evidence points to that computer's IPv4 connection and not to the site:

| Download from the same computer | Failed |
| --- | --- |
| cdnjs (unrelated site) over IPv4 | 9 of 30 |
| PyPI (unrelated site) over IPv4 | 19 of 30 |
| cdnjs over IPv6 | 0 of 30 |

Render offers this site over IPv4 only, so the fault shows here. In a separate test of 42 page loads, 4 failed, all with this error. Pages opened from a different network loaded normally, but that was a small number of loads.

## Unchanged

- The three existing Render services: same settings and same last-changed times as before
- RC4, PR #15 and PR #16, `main` and the other branches. PR #17 is still a draft
- No tags or GitHub Releases

## Limits and open items

1. **The professional licensing review is missing.** The owner chose to publish without it. This static route sends Render no GPL packages, but nobody qualified has reviewed it.
2. Container images and the GitHub Release stay blocked.
3. One unused Render plan, Blueprint `exs-dclpfdifngtc73dcsdj0`, was never applied. It would have named the site `agentproof-demo-gdbx`. It has created nothing. The live site uses `exs-dclpfig473hc73f3e3lg`.
4. Render shares monthly bandwidth across the workspace. Heavy traffic could reach that limit.
5. These results describe the commit above. Repeat the [checks](static-demo.md#checks-after-a-deployment) after any change.
