# AgentProof AI 1.0.0 release readiness

**Engineering: READY. Professional licensing review: MISSING. Publication: BLOCKED.**

23 December 2026 · candidate **rc4** · [draft PR #15](https://github.com/Ankit-builds1/agentproof-ai/pull/15)

The static demo source and README were merged into `main` on 23 December 2026 in [pull request 18](https://github.com/Ankit-builds1/agentproof-ai/pull/18). Nothing has been tagged, released or published as an image, and rc4 has not been deployed. This report claims no licensing clearance.

**Hosted demo.** A [static demo](https://agentproof-demo.onrender.com) has been live since 23 December 2026. It is separate from rc4 and contains no container. See the [live verification report](AGENTPROOF-LIVE-VERIFICATION.md). The points below cover the container route, which has not been deployed. See the [container demo report](AGENTPROOF-PUBLIC-DEMO-READINESS.md). The [separate assessment](hosted-demo-assessment.md) replaces this report's statements about that route. It found missing notices in rc4's browser files and a corrected build. The same notices are missing from both rc4 images, so container images need them too.

## Release candidate

Identify rc4 by digest only. An earlier build used the same tag.

| Image | Index digest |
| --- | --- |
| Local product | `sha256:9b3f07a2a90400f542233d5f306dd745080286767bbe7aa187daa2833eb445a8` |
| Read-only demo | `sha256:2dcd17dfd9284d11a18e1e69641647f47badeef348f68cea8b8600fa9c342b18` |

Built from [7b9406b](https://github.com/Ankit-builds1/agentproof-ai/commit/7b9406b582456fd83bbb7b38a2fc08a451ea1b58). None of its 108 build-context files has changed on `codex/ap-11-public` since. The [rc4 manifest](rc4-manifest.json) records platform, config, layer and attestation digests, with checksums for each archive, SBOM, scan and provenance file.

## Closure items

| Item | Result |
| --- | --- |
| 1. `utmps` and `skalibs` | **Done.** [Two supplemental records](../../release/compliance/supplemental-components.json) and shipped notices, both checked by the gate. Both libraries and BusyBox rebuilt to the same files |
| 2. Private review package | **Ready, not sent.** Built from the committed files. Each member was read back and matched its checksum |
| 3. Source delivery | **Proposal ready.** [Location, retention and draft texts](source-delivery-proposal.md) for the reviewer. Not in effect |
| 4. rc4 evidence | **Frozen.** Every blob, digest link and provenance subject checked. Reloading the archives gives the same digests |
| 5. Render | **Ready to deploy after approval.** Staging passes. No Render service runs this container |
| 6. Merge plan | **Partly done.** The static demo is on `main`. The [remaining work](merge-plan.md#remaining-work) is in one draft pull request |
| 7. Historical images | **Separated.** [Register](image-register.json) of 11 images with sharp and 10 other old builds. Neither rc4 image has a sharp or libvips file in any layer |

## Checks on the exact rc4 digests

- Both packaged browser flows passed.
- The repository's container checks passed. They cover write denial, host guards, decision digests, refused settings, volume recovery, child failures and shutdown.
- All staged HTTPS checks passed at 0.1 CPU and 512 MB. The demo was ready in 13.8 seconds.
- The offline scans list 79 and 78 packages, with no known vulnerabilities and no secrets, using the database of 22 December. GitHub scans the same build inputs with a fresh database on each push.
- The scanner's SBOM cannot see code that is compiled into other files. Read it with the [reconciled inventory](component-reconciliation.json) and the two supplemental records.

## Render

This section covers the container route. The live static demo does not use it.

[render.yaml](../../render.yaml) now sets the Singapore region and turns preview deployments off. The region cannot be changed after the service is created, so confirm it before approval. The file is valid against Render's schema.

- **Do not deploy the container from `main` today.** Its images no longer include sharp, but they lack the operating system and Python notices until the [remaining work](merge-plan.md#remaining-work) is merged.
- Render builds its own image from the approved commit. Its digest will not be rc4's.
- [Free services in a workspace share 750 hours a month](https://render.com/docs/free) and all stop when the hours run out. This workspace already has three other web services, so check usage first.
- Hosted TLS, routing, build limits and wake-up time are still untested.

## Remaining external requirements

These cannot be met by more engineering.

| # | Requirement | Who | Needed for |
| --- | --- | --- | --- |
| 1 | Engage a qualified open-source licensing professional | Owner | All routes |
| 2 | Written, signed assessment of each route, naming the commit and image digests | Reviewer | All routes |
| 3 | Answers to the [brief's questions](licensing-review-brief.md#questions), and any changes they require | Reviewer, then project | The routes affected |
| 4 | Approved source location, offer, distributor name, contact and retention | Reviewer and owner | Container images. Other routes if the reviewer says so |
| 5 | Reviewed change to the publication gate that records the assessment. The gate always blocks today | Project, after 2 | Container images |
| 6 | Separate approvals for each merge, the tag, the release, each image and the Render deployment | Owner | Each step |
| 7 | Twelve [hosted checks](../launch/render.md#hosted-acceptance-after-deployment) on the live demo | Project, after deployment | Sharing the demo link |

**Shortest path to a public demo:** ask for the live static demo and source release to be assessed first, and leave container images out of v1.0.0.

## Known limits

- 25 Rust packages are compiled in without traceable machine code. They are treated as present, and none has GPL, LGPL or MPL terms.
- Alpine's own GCC packages were not rebuilt from source.
- The images are not bit-for-bit reproducible, and the local builder has no signed identity.
- Library replacement is unproven for the old images with sharp. They are not proposed for distribution.
- All rc4 archives and private packages are on one computer. Keep a second copy.

Details are in the [AP-11 report](../ap-11-controlled-rebuild-compliance.md).
