# Static demo

**The website is not live. Deployment status: NOT DEPLOYED, waiting for the owner's separate authorization.**

23 December 2026. This is a technical report, not licensing clearance. The professional licensing review is still **MISSING**.

## Why this route

The [container route](AGENTPROOF-PUBLIC-DEMO-READINESS.md) makes Render download, store and run GPL-2.0 packages. Whether that counts as giving Render a copy is an [open legal question](hosted-demo-assessment.md#open-legal-question). This route avoids it: Render receives finished page files and nothing else.

| Point | Container route | Static route |
| --- | --- | --- |
| GPL, LGPL or MPL packages sent to Render for this project | Yes | None |
| What Render does | Builds and runs a container | Serves the files in `site/` |
| Server, database or API | Yes, read-only | None |
| Free service hours, sleep and cold start | Uses shared hours, sleeps | Not used, no sleep |
| Region | Singapore | Render's global network. No region setting |

GitHub's test machines still build the containers for the existing checks. This route does not change that.

## How it works

- `AGENTPROOF_MODE=static` builds the same dashboard code as plain files. The API routes and request proxy are left out of the build.
- [`frontend/recorded`](../../frontend/recorded) holds one snapshot of the two synthetic runs and the sample report. The build accepts it only if both decisions match the pinned digests.
- [`release/static_site.py`](../../release/static_site.py) builds, checks, lays out and probes the site.
- [`release/static/SHA256SUMS`](../../release/static/SHA256SUMS) lists all 104 files.
- The `demo-site` branch holds `site/`, that list, a licence, a short README, a Git line-ending rule and [`render.yaml`](../../release/static/render.yaml). It has no source code, package list, container or archive.

**104 files, not 105.** The prototype had a 105th file that always said "connected", copied from the old server. The page now reads the recorded run list instead and shows an error if it cannot.

**Honest status.** "API health: Healthy" is now "Run history: Recorded data loaded". It appears only after the browser has read and validated the run list. The Connection page is now Site status. The server version keeps its own wording.

**Repeat builds.** Two things made builds differ, and both are fixed.

- Next.js derives chunk names from the full folder path. The tool now always builds a clean copy in one fixed folder.
- Next.js adds pages in the order that parallel work finishes. The first run of the new GitHub check caught this, after two local builds had matched by chance. The static build now sorts the pages first.

## Sections

VERIFIED means tested on the finished files with a local file server. Nothing has been checked on Render.

| Section | Address | Status |
| --- | --- | --- |
| Overview | `/` | VERIFIED |
| Run history and details | `/runs/`, `/runs/<id>/` | VERIFIED |
| Trace Explorer | `/trace/` | VERIFIED |
| Findings and evidence | `/findings/` | VERIFIED |
| Comparison | `/compare/` | VERIFIED |
| Reports and replay | `/reports/` | VERIFIED |
| Licences and notices | `/licences/`, `/third-party-notices.txt` | VERIFIED |

One difference from the server version: an unknown run address shows "Page not found".

## Checks

| Check | Result |
| --- | --- |
| Repeat builds | 16 of 16 identical, across Node 22 and 24, on one processor core and under load |
| Browser tests on the static files | 7 passed: navigation, links, evidence, errors, status wording, phone menu, no uploads |
| Accessibility and layout | No axe violations. No sideways scrolling at 1440, 390 or 320 pixels |
| Python and Vitest | 310 and 141 passed |
| Existing server demo and local product | 6 and 10 browser tests passed |
| Data | Two synthetic runs and one sample report. Both decision digests match |
| File types | HTML, JavaScript, CSS, fonts, SVG, text and JSON. No program, archive or source map |
| Private content | No credentials, email addresses, personal or computer paths found |
| Notices | The bundler lists 37 packages in the browser files. Each is on the Licences page and in the full notices, as are the eight pieces embedded in Next.js |

The notice file mentions folder names inside the container, such as `/srv/web`. They show where each licence came from and describe no real computer.

An existing HTTPS test failed at random, in 3 of 8 runs on the parent commit. Its stand-in server used one TLS connection from two threads, which Python 3.12 does not support. The stand-in now uses one thread, and 25 repeat runs passed.

A new GitHub check, **Static files match source**, builds the site three times, compares each build with the list and the `demo-site` branch, then runs the browser tests.

## Render configuration

One static site, `agentproof-demo`, from the `demo-site` branch. Automatic deploys and previews are off. Render requires a build command, so it is set to `true`, which does nothing. `SKIP_INSTALL_DEPS` is set, and the branch has no package list to install from.

The Blueprint also sets a content security policy that allows only the site's own files, plus `no-referrer` and `nosniff`.

Static sites use the workspace's shared [bandwidth and build minutes](https://render.com/docs/free), so heavy traffic could still reach a limit.

## Checks after deployment

1. Confirm that Render deployed the approved `demo-site` commit, created one static site and changed no other service.
2. Confirm HTTPS and the redirect from HTTP.
3. Run `uv run --locked python -m release.static_site probe https://<assigned name>`. It compares every file and page with the list, checks the headers and the not-found page, confirms that no server route exists, tries write requests and then compares the files again.
4. Open all seven sections on a desktop and a phone, including `/findings` without the final slash.
5. Read the Render build log and confirm that nothing was installed.
6. Suspend the site if anything unsafe appears.

How Render answers write requests and addresses without a final slash is unknown until then. No program can receive a write in any case.

## Remaining limits

- The professional licensing review is missing.
- Container images and the GitHub Release stay blocked.
- Changing the site means building again, updating the list and committing to `demo-site`.
