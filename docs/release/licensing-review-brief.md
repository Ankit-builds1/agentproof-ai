# Brief for the licensing reviewer

**Status: no reviewer has been engaged. No approval exists.** This page prepares the review. It is a technical summary by the project, not legal advice.

## The project

AgentProof AI tests AI agents against synthetic data. The project's original work is licensed under Apache-2.0, and the source is public in this repository. No release, container image or hosted service has been published. This brief makes no statement about present or future commercial use. Please ask the project if that affects the review.

## What might be made available

| Route | What a recipient gets |
| --- | --- |
| A. Hosted demo | A website run by Render from the public source. Visitors download only the browser files. Render builds and runs the container |
| B. Source release | A Git tag. Users build the container themselves, and the build downloads third-party packages from their usual sources |
| C. Published container images | Complete images with Alpine Linux, Python, Node.js and all packages |

The routes may carry different duties. Please assess each one separately.

## Facts to rely on

- Packages that webpack puts in the browser files declare MIT, ISC, Apache-2.0, 0BSD or OFL-1.1. Next.js's React copies carry MIT text in the notice file. No GPL, LGPL or MPL package appears. Next.js's prebuilt polyfill file is delivered too. Its contents were not itemised, so please check it against the notices.
- The site serves `/third-party-notices.txt` and links to it.
- The images contain 27 records with GPL, LGPL, MPL or GCC runtime terms. Most are standard Alpine packages.
- sharp and libvips are no longer in the images.
- An older BusyBox (GPL-2.0) sits in the base image layer. Images carry it as well as the current one.
- BusyBox contains two ISC libraries, utmps and skalibs, that Alpine does not list. The project found this on 23 December and added their notices.
- 25 Rust packages are compiled in without traceable machine code. The project treats them as present. None has GPL, LGPL or MPL terms.
- The inventory has 639 records. The presence of each is settled. The project compared the licences of 560 individually, 316 flagged and 244 unflagged. The other 79 unflagged records had only their presence checked.
- These are technical findings. No record has received professional legal clearance.

## Questions

1. **Hosted demo.** Does route A need anything beyond the current notices and links? Does Render building and running the container count as distribution to anyone?
2. **Source release.** Does route B create duties for packages that the user's own build downloads?
3. **Images.** For route C, is the source bundle complete and usable for the GPL and LGPL packages? Which delivery method and retention period should be used?
4. **GCC runtime files.** Do the copies in the pydantic-core and greenlet wheels qualify for the GCC Runtime Library Exception? Their origins are established. The pydantic-core copy was rebuilt byte for byte from GCC source, and the GCC source, patches and scripts are in the source package. The supporting toolchain sources, such as binutils and GMP, are only pinned by checksum. Is that enough?
5. **MPL data.** Are the notices and source for the two CA certificate bundles sufficient?
6. **Untraceable packages.** Is it acceptable to treat the 25 Rust packages as present and ship their notices?
7. **Superseded layer.** Does the older BusyBox in the base layer need its own source delivery? The source package includes it.
8. **Fonts.** Do Manrope and JetBrains Mono meet the OFL terms as packaged?
9. **Per-build keys.** Published images would contain unused Next.js keys. Is there any concern beyond the security note?

## Materials

An engaged reviewer will receive two private packages from the project. One holds the reports, inventories, notices, software bills of materials, provenance and dependency graphs. The other holds the source for the copyleft components. Neither is public or approved for wider distribution. The public documents are listed here.

- [AP-11 report](../ap-11-controlled-rebuild-compliance.md)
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
