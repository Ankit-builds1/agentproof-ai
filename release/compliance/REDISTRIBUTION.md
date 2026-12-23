# Distribution review for AgentProof AI 1.0.0

**Binary publication is BLOCKED for both Linux x86-64 images.** This technical inventory records the evidence available for the candidate. The owner still needs to resolve the items below and approve each delivery channel. It provides no legal opinion or source offer.

## Read the inventory

[components.json](components.json) records upstream names, versions or enclosing revisions, source references, scope, targets, license evidence, notice locations and actions. The rows cover both build paths. Scope distinguishes build inputs, embedded code, installed packages and superseded copies. A compiler dependency or a conservative attribution is not proof that the final executable contains that code. Archive line numbers are inclusive and one-based, counting LF separators. The original notices take precedence over the index. Preserve their spelling, copyright, permission, warranty, attribution and change statements.

- `OS-NOTICES.txt` covers Alpine, earlier layer copies and compiler runtime terms. The virtual `.python-rundeps` package has no payload. Use [alpine-inventory.json](alpine-inventory.json) for origin and recipe revisions.
- `PYTHON-NOTICES.txt` covers CPython, installed distributions, vendored packages, Rust and native inputs. Neither runtime installs the project's development group. The seed stage uses development tools. CPython's embedded ensurepip wheel remains even after pip removal. [native-verified.json](native-verified.json) and [cross-match.json](cross-match.json) refine the earlier library identifications. Matching code sections still leave differences in ELF metadata.
- `NODE-NOTICES.txt` is `frontend/public/third-party-notices.txt` in the repository. It includes Node.js, bundled and vendored JavaScript, fonts and native inputs. Keep it reachable through the dashboard's Third-party notices link wherever browser assets are served. Review those assets before enabling public access.
- The archive contains separate local and demo package lists from the scanners. Both include the first-party dashboard. Only local includes the AgentProof Python distribution. Apache-2.0 applies to original work. The example runs use project-authored synthetic fixtures. No external dataset or model weights are needed.

- [supplemental-components.json](supplemental-components.json) records `utmps` and `skalibs`, two ISC libraries inside `/bin/busybox` that the 639 records missed. Their notices are at the end of `OS-NOTICES.txt`. It also records eight pieces of third-party code inside Next.js browser files, with notices at the end of `NODE-NOTICES.txt`. The checks fail if a record or its notice is incomplete.

## Packages removed after the review

[excluded.json](excluded.json) lists six npm packages that the images no longer contain, including sharp and its LGPL libvips library. The dashboard never used them. The checks fail if any of them returns. All original records, flags and [relinking findings](native-relink.md) are kept and describe the earlier images. This removes one relinking question. It does not clear the images for distribution.

## Actions by component

Apply all relevant rows in the action column to each component. Flags identify terms to check, including alternatives in multi-license expressions. Review the chosen grant, version, exceptions and actual files before deciding which obligations apply. Do not infer an SPDX identifier from a package name.

| Action | What to preserve or supply |
| --- | --- |
| `retain` | Include upstream copyright, terms, disclaimers and required attribution with copies and accompanying materials. Retain source headers. Check notices for any change or marking conditions. |
| `apache` | Include the [Apache license](https://www.apache.org/licenses/LICENSE-2.0#redistribution), applicable NOTICE content and prominent indications of changed files. Respect patent and trademark limits. |
| `gpl` | Identify the applicable grant for each binary and layer. Assemble complete matching source, modifications, configuration, scripts controlling compilation and installation, and installation information where required. Choose a permitted delivery route under [GPLv2 section 3](https://spdx.org/licenses/GPL-2.0-only.html) or [GPLv3 section 6](https://spdx.org/licenses/GPL-3.0-only.html). Preserve modification dates, notices and recipient rights. |
| `gcc-exception` | Retain the [GCC Runtime Library Exception](https://www.gnu.org/licenses/gcc-exception-3.1.html). Check eligibility of the compilation process separately from redistribution of the runtime library itself. |
| `lgpl` | Include the applicable library and GPL texts, notices of use and changes, covered library source and installation scripts. Verify compatible library replacement or supply usable application objects and relinking instructions. Preserve modification and reverse-engineering rights for debugging modifications. Check [LGPL 2.1](https://spdx.org/licenses/LGPL-2.1-only.html) or [LGPL 3](https://spdx.org/licenses/LGPL-3.0-only.html) and any earlier version recorded in the grants. |
| `mpl` | Preserve [MPL 2.0](https://www.mozilla.org/en-US/MPL/2.0/) notices where applicable. For Cairo, follow [MPL 1.1 sections 3.1–3.6](https://www.mozilla.org/en-US/MPL/1.1/). Preserve the initial developer credit, document changes and dates, and verify the source location, retention period and executable notice. Give recipients access to the covered source, including modified files, and explain how to obtain it. Verify certificate data and vendoring changes. |
| `ofl` | Preserve font copyrights, [OFL](https://openfontlicense.org/open-font-license-official-text/) and reserved names. Check modifications, subsetting and naming before delivery. Never sell a font by itself. |
| `cc-by` | Preserve attribution, source, [license link](https://creativecommons.org/licenses/by/4.0/) and indications of changes for covered data, including caniuse-lite where distributed. |
| `special` | Check the referenced grant individually for acknowledgment wording, advertising, patent, name use, alteration or other conditions. Preserve required credits in recipient documentation. |
| `review` | Resolve ambiguous terms, parent-version attribution, scope or provenance against the exact files. Record the evidence or remove the affected material and rebuild. |

## Binary release checklist and unresolved work

Repeat for **each** target and platform. A source URL, successful build or passed scanner check alone cannot clear a step.

- [ ] Freeze the approved commit, image manifest and all layer hashes. Compare files, base images and lockfiles, including earlier BusyBox, SQLite and Kerberos copies. Resolve every `review` and `special` entry, including any generic license template without an identified copyright holder. Reconcile those against package-specific notices and source headers. Establish the exact inclusion and licensing of bundled code that lacks standalone version metadata.
- [ ] Follow [SOURCES.md](SOURCES.md) and [source-map.json](source-map.json). Verify complete source bundles against built files, including Alpine packaging directories, certificate inputs, GCC toolchains, wheel repairs and upstream modifications. Capture changed-file disclosures. Verify permissions to convey each bundle.
- [ ] For any image that includes sharp, rebuild and relink a modified covered static library in sharp-libvips. Supply the required archives, object files, scripts, flags and installation information. Test recipient replacement of affected system and wheel libraries. Loading an external copy of the same libvips tests a narrower property.
- [ ] Choose an appropriate source delivery method for each grant and distribution channel. Test access as a recipient and document retention, availability and responsibility. An upstream URL list cannot stand in for a required offer.
- [ ] Review the final browser assets and their attributions, preserve the project LICENSE and applicable upstream terms, attach the verified notices and source materials to the exact artifacts, and verify checksums after transfer to a private staging area.
- [ ] Repeat scans and functional checks. Resolve remaining findings with the owner and obtain separate written approval before any binary distribution. A different platform, base, dependency or bundle requires a new assessment.

## Rebuild the review archive

From the repository root, follow the container workflow's `docker save` and offline Trivy steps using `--list-all-pkgs` on each freshly built image. Keep raw reports private. With Python 3.12 run

```sh
python -m release.scan local.json demo.json
python -m release.notices local.json demo.json
```

The second command verifies pinned notice hashes, range bounds, component fields, versions and package sets. It creates `.artifacts/launch/AgentProof-1.0.0-notices.zip` and reads back every member. Extract into a clean directory and run `sha256sum -c SHA256SUMS` there. Compare the ZIP hash independently. Only the sanitized package names and versions enter the archive from the scans. A successful comparison cannot establish complete static code coverage or satisfy the outstanding distribution obligations.
