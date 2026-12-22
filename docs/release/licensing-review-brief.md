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
- 32 components may or may not be present. None has GPL, LGPL or MPL terms. All their notices ship.
- The inventory has 639 records. The project assessed the 316 flagged ones individually. **244 unflagged records have not been individually reviewed.** The other 79 unflagged records had only their presence checked.
- These are technical findings. No record has received professional legal clearance.

## Questions

1. **Hosted demo.** Does route A need anything beyond the current notices and links? Does Render building and running the container count as distribution to anyone?
2. **Source release.** Does route B create duties for packages that the user's own build downloads?
3. **Images.** For route C, is the source bundle complete and usable for the GPL and LGPL packages? Which delivery method and retention period should be used?
4. **GCC runtime files.** Do the copies in the pydantic-core and greenlet wheels qualify for the GCC Runtime Library Exception? Is the source enough without the original toolchain patches?
5. **MPL data.** Are the notices and source for the two CA certificate bundles sufficient?
6. **Uncertain components.** Is it acceptable to treat all 32 as present and ship their notices?
7. **Unflagged records.** The 244 records without an individual review carry their notices forward. Five list GPL or MPL terms. Is a sample review enough, or does each one need checking?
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
