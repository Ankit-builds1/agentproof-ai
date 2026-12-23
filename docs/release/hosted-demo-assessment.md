# Hosted demo deployment assessment

**Technical assessment, 23 December 2026. Not legal advice and not licensing clearance. The container described here has not been deployed.**

The owner later chose the [static demo](static-demo.md), which is [live](AGENTPROOF-LIVE-VERIFICATION.md) and sends no container to Render.

This covers one route only: a public, read-only website run by Render. It does not cover container images or a GitHub Release. Those stay under their own [blockers](release-readiness.md#remaining-external-requirements). The professional licensing review is still **MISSING**.

## Result

| Question | Finding |
| --- | --- |
| Can rc4 be hosted as it is? | **No.** Its notice file misses third-party code that the site sends to visitors |
| Is that fixed? | **Yes, in a separate build.** One image input changed: the notice file. rc4 is untouched |
| Does the server's GPL, LGPL or MPL code reach visitors? | No. None of it is in any file the site delivers |
| Is there AGPL or similar network-licence code? | None found |
| Is any other obligation unresolved for this route? | None identified. One legal question about hosting under GPL-2.0 is [left open](#open-legal-question) |

Results per file and per request are in [hosted-demo-evidence.json](hosted-demo-evidence.json).

The demo gained pages after this assessment. File counts and test results below describe the build from `b2fc847`. The [readiness report](AGENTPROOF-PUBLIC-DEMO-READINESS.md) has the results for the current build. Its dependencies and notice file are the same.

## The specific blocker found

Next.js 16.5.2 puts code from other projects into its browser files without listing it. The original inventory followed package folders and missed it. The site's notice file did not credit these items.

| Code | Licence | Delivered in |
| --- | --- | --- |
| core-js 3.38.1, whatwg-fetch 3.0.0, object-assign 4.1.1 | MIT | Polyfill file for old browsers |
| mitt 1.1.3 (edited), htmlescape (basis) | MIT | Next.js main file |
| quicklink (four lines, changed) | Apache-2.0 | Next.js main file |
| escape-string-regexp, modern-normalize (small basis) | MIT | Next.js main and not-found files |

MIT asks for its notice "in all copies or substantial portions". Visitors download these files, so hosting does not avoid that condition. The last two items are very small and are credited as a precaution.

**Correction.** The notices were added to the end of `third-party-notices.txt`, with records S3 to S10 in the [supplemental inventory](../../release/compliance/supplemental-components.json). The publication gate checks them. A new frontend test fails if a Next.js upgrade changes the core-js version.

## What runs where

**Licence search.** No AGPL, SSPL, EUPL, OSL or similar licence is among the 639 inventory records or the 79 SBOM components. The word "Affero" appears only inside the GPL-3.0, MPL and similar licence texts.

**Server image.** 27 records have GPL, LGPL, MPL or GCC runtime terms.

| Component | Role in the demo |
| --- | --- |
| libgcc, libstdc++, libgcc inside pydantic-core, xz-libs | Loaded while the demo runs |
| BusyBox, ssl_client, apk-tools, scanelf, alpine-baselayout, musl-utils | In the image. No running process uses them |
| readline, gdbm, keyutils, libcom_err, libintl, libnsl, greenlet's GCC libraries | In the image. Not loaded |
| CA certificates and certifi (MPL) | Data files. The demo's own code calls only its local service |

**Build stage only.** `npm ci` also downloads libvips (LGPL), lightningcss and axe-core (both MPL) to the build machine. They are in neither the final image nor the browser files.

**Browser files.** The site delivers 52 files: JavaScript, styles, two font families, one drawing and the notices. They contain 34 npm packages, Tailwind's styles, webpack's loader and the items above. Licences are MIT, ISC, Apache-2.0, 0BSD and OFL-1.1. Every one now has its notice in the notice file linked from the site menu.

## Does hosting give visitors a copy?

| Material | What visitors get | Terms that apply |
| --- | --- | --- |
| Server programs and libraries | Only responses over the network | GPL-3.0 section 0 says interaction through a network "with no transfer of a copy, is not conveying". GPL-2.0 section 0 leaves running the program outside its scope. No AGPL-style term was found |
| Browser files | Real copies | Notice conditions of the permissive licences and OFL. Met by the corrected notice file |
| Example data | Copies | The project's own synthetic data |

This check supports the first row: all 6,853 files in the image were tried as web addresses in several forms, 24,018 requests in total. Only the 52 delivered files were returned.

## What Render receives

1. The public repository. It contains licence texts and package lists, but no GPL, LGPL or MPL program code.
2. During the build, Render's machine downloads the base images and packages directly from Docker Hub, GitHub, Alpine, npm and PyPI.
3. Render [stores the built image in a private registry](https://render.com/docs/docker) and caches the build layers.
4. Render's [terms](https://render.com/terms) make the owner responsible for the content's rights. The summary read for this check found nothing about open-source licences.

The project does not upload an image, and none should be uploaded for this route. A prebuilt image would hand over binaries and bring in the container image blockers.

### Open legal question

GPL-3.0 section 2 expressly allows giving a program to someone who runs it only for you. GPL-2.0 has no such sentence, and the FSF's [GPL-2.0 FAQ](https://www.gnu.org/licenses/old-licenses/gpl-2.0-faq) treats giving copies to contractors for use elsewhere as distribution. Here Render fetches those packages itself, so the project does not appear to give it a copy. Only a lawyer can settle that point.

If the answer were different, the duty would be to give **Render** the source, not visitors. The [source archive](source-delivery-proposal.md) for these packages is ready for that.

## Safety of the public demo

Tested on rc4 and again on the corrected build, with the same results.

| Check | Result |
| --- | --- |
| Downloadable image, database, server code, source maps | None |
| Requests that try to change something (POST, PUT, PATCH, DELETE) | 540 refused, including attempts to bypass the guards or use a token |
| OPTIONS and TRACE | OPTIONS returns no content. TRACE returns an error page. Neither changes anything |
| Running code or uploading reports | No route. Both report actions are refused before the body is read |
| Owner credentials | None in the environment. The program refuses to start if one is set |
| Database and files | Unchanged after all requests. Read-only file system, non-root user |
| Data | Two synthetic runs and one sample report |

One cosmetic point: a TRACE request writes an error to the log. It can add noise but exposes nothing.

## Proposed deployment

| Setting | Value |
| --- | --- |
| Branch | `codex/hosted-demo`: the rc4 source plus the notice correction. No merge needed |
| Local test build | `sha256:5199c4aa32a44714546032a842d92330932b9da957dab439bea81e1de867d8d4`, from commit `b2fc847` |
| Service | Render Blueprint, free plan, Singapore, automatic deploys and previews off |

`render.yaml` no longer names `main`. Render then uses the Blueprint's own branch, so it cannot build `main`, whose image still included sharp when this was written. Render builds its own image, so its digest will differ from the local one.

The corrected build passed the browser flow, container checks and staged HTTPS checks, and was ready in 13.5 seconds at 0.1 CPU. Its scan lists 78 packages, with no known vulnerabilities or secrets. Only the notice file, Next.js build IDs and per-build files differ from rc4.

**Capacity.** The workspace's three free services show between 24 and 110 active hours for December up to the 23rd, out of [750 shared hours](https://render.com/docs/free).

### After authorization

1. Push the branch and open a draft pull request, so that all seven GitHub checks run. Stop if one fails.
2. Create the Blueprint and review its plan. Stop if it shows a charge or touches another service.
3. Approve the plan. Record the deployment ID, commit and address.
4. Run the [twelve hosted checks](../launch/render.md#hosted-acceptance-after-deployment), a restart and a log review.
5. If anything unsafe appears, suspend the service.

The owner decides whether to deploy without a professional review. This assessment lowers the uncertainty. It does not remove it.
