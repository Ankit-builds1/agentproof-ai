# Corresponding source delivery proposal

**Status: proposal for professional review. Not in effect.** No source location is public, no offer has been made and no image has been published. This is a technical plan, not legal advice.

## What needs source

The rc4 images deliver 27 inventory records with GPL, LGPL, MPL or GCC runtime terms. Licence names below come from the [component register](../../release/compliance/components.json).

| Licence family | Delivered components | Source folder in the archive |
| --- | --- | --- |
| GPL-2.0-only | alpine-baselayout, apk-tools and libapk, scanelf, BusyBox and ssl_client r13, BusyBox and ssl_client r9 in the base layer | `runtime/alpine-baselayout`, `apk-tools`, `pax-utils`, `busybox`, `superseded/busybox` |
| GPL-3.0-or-later | gdbm, readline | `runtime/gdbm`, `readline` |
| LGPL, some with GPL parts | keyutils-libs, libcom_err, libintl, libnsl, xz-libs, musl-utils (GPL and permissive) | `runtime/keyutils`, `e2fsprogs`, `gettext`, `libnsl`, `xz`, `musl` |
| GCC runtime | libgcc and libstdc++ from Alpine 3.25, and the copies inside the pydantic-core and greenlet wheels | `runtime/gcc`, `other_sources`, `toolchain`, `greenlet/gcc` |
| MPL-2.0 | Two CA certificate packages, certifi inside Python's bundled pip | `runtime/ca-certificates`, `other_sources/ensurepip` |

BusyBox also contains `utmps` and `skalibs`. Their ISC licence asks only for the notice, which ships. GPL-2.0 section 3 defines complete source as "all modules it contains", so their source is in `static/`. See the [supplemental records](../../release/compliance/supplemental-components.json).

## The archive

`AgentProof-1.0.0-rc4-corresponding-source-REVIEW-ONLY.tar`

- SHA-256 `46c4561b8d66ff4929d86383842b02ae84a0030098630f9b2470dedff2610679`
- 351 members, 373,678,080 bytes. It is private
- It replaces the 22 and 23 December archives and adds the binutils, GMP, MPFR, MPC, musl 1.2.5 and kernel header sources used to rebuild the pydantic-core GCC runtime
- `README.txt` has build and replacement instructions, `INDEX.json` maps each record to its files, and `SHA256SUMS` covers every other member

An offline container fetched it by link and verified all 350 listed files. It rebuilt `skalibs` and `utmps` with the same library files as Alpine's, then built BusyBox against those copies. The result equals `/bin/busybox` in both rc4 images. The [AP-11 report](../ap-11-controlled-rebuild-compliance.md#corresponding-source-and-recipient-test) covers the other packages, which have the same files here. Alpine's own GCC packages have not been rebuilt.

## Proposed public location

Nothing below exists yet.

| Route | Proposal |
| --- | --- |
| A. Hosted demo | Visitors receive browser files only. Keep the notices link. Add a source link if the reviewer asks for one |
| B. Source release | Tag and GitHub Release from this repository. Users download third-party packages from their original sources |
| C. Container images | Publish the images and the source archive as versioned packages in the **same** GitHub Container Registry account, and attach the archive to the GitHub Release as a second copy |

For route C the proposed names are `ghcr.io/ankit-builds1/agentproof-ai` and `ghcr.io/ankit-builds1/agentproof-ai-source`. The licence texts explain the choice.

- GPL-2.0 section 3 accepts equivalent access to source "from the same place" as the binary. One registry account is closer to that than two services.
- GPL-3.0 section 6(d) also allows a different server if clear directions sit next to the object code.
- MPL-2.0 section 3.2 requires telling recipients how to get the source.

GitHub [allows release files under 2 GiB](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases), and this archive is under 0.4 GiB.

**Recommended order.** Ask for routes A and B to be reviewed first, and publish no images in v1.0.0. The source archive and offer are then ready but unused unless the reviewer says otherwise. Route C can follow later.

## Limits the reviewer should know

- The rc4 images hold the licence texts but no text saying where the source is. Directions can sit on the package and release pages without changing rc4. If they must be inside the image, a new candidate is needed.
- Render would build its own image from the approved commit. Its digest will differ from rc4.
- Python's optional `readline` and `_gdbm` modules load the GPL-3.0-or-later libraries. AgentProof imports neither.

## Retention

Proposed commitment: keep the archive available without charge while any matching image is available, and for at least three years after the last one is withdrawn. Check the download and its checksum every quarter and after any change to the account. A new image needs a new archive.

## Draft notice next to the images

> **DRAFT. Not an offer. For professional review only.**
>
> This image contains software under the GNU GPL, GNU LGPL and Mozilla Public License. Licence texts are in `/srv/notices`. The complete corresponding source for this exact image is available at no charge from [source package link], SHA-256 [checksum]. It includes build scripts and instructions for rebuilding and replacing the covered libraries.

## Draft written offer

Use this only if the reviewer recommends an offer as well as, or instead of, direct download. An offer binds the owner for at least three years.

> **DRAFT. Not an offer. For professional review only.**
>
> For at least three years from the date you received this AgentProof AI 1.0.0 container image, the distributor will give any third party a complete machine-readable copy of the corresponding source code for the GPL and LGPL components it contains. The charge will be no more than the cost of physically performing the distribution. State the image digest in your request. Contact: [name and lasting contact address].

The bracketed fields stay empty until the owner decides them.

## Decisions needed

| Decision | Who |
| --- | --- |
| Is the archive complete for each licence and route? | Reviewer |
| Is same-account hosting enough, and where must the directions appear? | Reviewer |
| Is a written offer needed or advisable? | Reviewer |
| Distributor name, contact address and retention commitment | Owner |
| Publish route C at all | Owner |
