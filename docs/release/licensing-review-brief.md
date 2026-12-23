# Brief for the licensing reviewer

**Status: no reviewer has been engaged. No approval exists.** This page prepares the review. It is a technical summary by the project, not legal advice.

## The project

AgentProof AI tests AI agents against synthetic data. The project's original work is licensed under Apache-2.0, and the source is public in this repository. No release or container image has been published. A [static demo](https://agentproof-demo.onrender.com) went live on 23 December 2026 at the owner's decision and without this review. This brief makes no statement about present or future commercial use. Please ask the project if that affects the review.

## What might be made available

| Route | What a recipient gets |
| --- | --- |
| A. Hosted demo | A website run by Render from the public source. Visitors download only the browser files. Render builds and runs the container. Not deployed. The live site is a static alternative that sends Render only finished browser files. See the [static demo report](static-demo.md) |
| B. Source release | A Git tag. Users build the container themselves, and the build downloads third-party packages from their usual sources |
| C. Published container images | Complete images with Alpine Linux, Python, Node.js and all packages |

The routes may carry different duties. Please assess each one separately.

The project suggests assessing A and B first. Images could then stay unpublished in v1.0.0. The [source delivery proposal](source-delivery-proposal.md) covers route C.

## Candidate

This brief covers rc4. The [manifest](rc4-manifest.json) has its commit, image digests and evidence checksums. Older images are listed in a separate [register](image-register.json). Some contain sharp and libvips. They are not proposed for distribution and are outside this review.

## Facts to rely on

- Packages that webpack puts in the browser files declare MIT, ISC, Apache-2.0, 0BSD or OFL-1.1. Next.js's React copies carry MIT text in the notice file. No GPL, LGPL or MPL package appears. Next.js's prebuilt polyfill file is delivered too. It contains core-js, whatwg-fetch and object-assign, all MIT. rc4 lacks their notices and those of five smaller items. The [hosted demo assessment](hosted-demo-assessment.md) lists them and the correction.
- The site serves `/third-party-notices.txt` and links to it.
- The images contain 27 records with GPL, LGPL, MPL or GCC runtime terms. Most are standard Alpine packages.
- No layer of either rc4 image has a sharp or libvips file.
- readline and gdbm are GPL-3.0-or-later. Python's optional modules load them. AgentProof imports neither module.
- An older BusyBox (GPL-2.0) sits in the base image layer. Images carry it as well as the current one.
- BusyBox contains two ISC libraries, utmps and skalibs, that Alpine does not list. The project found this on 23 December, added their notices and [recorded them](../../release/compliance/supplemental-components.json). Both were rebuilt from source and give the shipped BusyBox.
- 25 Rust packages are compiled in without traceable machine code. The project treats them as present. None has GPL, LGPL or MPL terms.
- The inventory has 639 records. The presence of each is settled. The project compared the licences of 560 individually, 316 flagged and 244 unflagged. The other 79 unflagged records had only their presence checked.
- These are technical findings. No record has received professional legal clearance.

## Questions

1. **Hosted demo.** Does route A need anything beyond the current notices and links? Does Render building and running the container count as distribution to anyone?
2. **Source release.** Does route B create duties for packages that the user's own build downloads?
3. **Images.** For route C, is the source bundle complete and usable for the GPL and LGPL packages? Are the [proposed location, notice, offer and retention](source-delivery-proposal.md) suitable?
4. **GCC runtime files.** Do the copies in the pydantic-core and greenlet wheels qualify for the GCC Runtime Library Exception? Their origins are established. The pydantic-core copy was rebuilt byte for byte from GCC source, and its complete toolchain source is in the source package. Is that enough?
5. **MPL data.** Are the notices and source for the two CA certificate bundles sufficient?
6. **Untraceable packages.** Is it acceptable to treat the 25 Rust packages as present and ship their notices?
7. **Superseded layer.** Does the older BusyBox in the base layer need its own source delivery? The source package includes it.
8. **Fonts.** Do Manrope and JetBrains Mono meet the OFL terms as packaged?
9. **Per-build keys.** Published images would contain unused Next.js keys. Is there any concern beyond the security note?
10. **GPL-3.0 libraries.** Do readline and gdbm create any duty for route C beyond source and notices?
11. **Directions to source.** The rc4 images do not say where their source is. Is text beside the image enough, or must it be inside?

## Materials

An engaged reviewer will receive two private packages from the project. One holds the reports, inventories, notices, software bills of materials, provenance and dependency graphs. The other holds the source for the copyleft components. Neither is public or approved for wider distribution. The public documents are listed here.

- [Release-readiness report](release-readiness.md) and [AP-11 report](../ap-11-controlled-rebuild-compliance.md)
- [Reconciled inventory](component-reconciliation.json) and [original records](../../release/compliance/components.json)
- [Obligations by component](../../release/compliance/REDISTRIBUTION.md)
- [Source guide](../../release/compliance/SOURCES.md)

## Recording the outcome

Fill this in only after a real review. Leave it empty until then.

| Field | Value |
| --- | --- |
| Reviewer name and qualification | |
| Date and scope, by route | |
| Commit and image digests reviewed | |
| Findings and required actions | |
| Decision for A, B and C | |
| Signed report location | |
