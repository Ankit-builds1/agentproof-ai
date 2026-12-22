# AP-11 · Controlled rebuild and compliance closure

**AP-11: PARTIAL. Engineering checks: PASS. Publication clearance: BLOCKED.**

22 December 2026 · branch `codex/ap-11-controlled-rc` · candidate built from [22e3a30](https://github.com/Ankit-builds1/agentproof-ai/commit/22e3a30ecf320254393fac97d781625686ebccea) (local commit, not pushed when this was written) · started by Codex, completed by Claude Opus 5.6.

AP-11 cannot pass because no qualified open-source licensing professional has reviewed the project. That review is **MISSING**. Nothing was pushed, merged, tagged, released, published or deployed.

## Result

| Question | Before AP-11 | Now |
| --- | --- | --- |
| Can both images be traced to one clean commit? | No. Two revisions, contexts unknown | Yes for rc3. All 108 context files equal their Git blobs |
| Must the sharp/libvips library be relinked? | Yes, and the materials were unavailable | No. rc3 does not contain it |
| Components with unknown inclusion | 198 | 32, none under GPL, LGPL or MPL terms |
| Source for delivered copyleft components | Partial private cache | One indexed bundle, tested by rebuilding a library from it |
| Qualified licensing review | Missing | **Still missing** |

Machine-readable results are in [rc3-evidence.json](release/rc3-evidence.json). All 639 records are listed in [component-reconciliation.json](release/component-reconciliation.json). The [review brief](release/licensing-review-brief.md) lists the questions for the reviewer.

## The candidate

| | Local product | Read-only demo |
| --- | --- | --- |
| Tag | `agentproof-ap11-local:rc3-a` | `agentproof-ap11-demo:rc3-a` |
| Image index | `44ea6b1281fad31d50216835180646547d5b0a06e6604a9f441088830d69e9b2` | `e8a596dd6966a4beb2a737e24d8fba870dfc442ab41e7eb74be82b085d920991` |
| Linux amd64 manifest | `7fcebba19d145ab609ec378ff4e650f419960009bae5ffb1b1a360cb86766911` | `e7035daa6c183f1ec19432107ac7b5f478433dd2f9b74374f055d992b3f5f06e` |
| Files | 5,776 | 5,725 |
| Packages found by the scanner | 79 | 78 |

These are local, unpublished images. Three candidates were built.

- **rc1** (Codex) is `d589eef` unchanged. It still contains sharp.
- **rc2** removed sharp but used Windows line endings in its context. It was an experiment.
- **rc3** is the candidate. It uses repository line endings, as a GitHub or Render checkout would.

BuildKit recorded complete request data and the pinned base images. It marks resolved dependencies as incomplete, and the builder is a personal computer without a signed identity.

### Reproducibility

**rc3 is not bit-for-bit reproducible.** Each target was built twice from the same context.

- Demo: 43 files differ in content. 37 differ only by Next.js's random build ID. The other six are the snapshot and its checksum, Next.js per-build keys and the package install log.
- Local: 56 files differ in content. The extra differences come from webpack writing the same modules in a different order, which renames one small runtime file and changes the pages that refer to it.

Per-build Next.js preview and server-action keys are stored inside each image. The dashboard uses neither feature. Anyone who receives a published image could read them.

## What changed in the code

The dashboard never uses `next/image`. Next.js included sharp only for its image optimizer, so [next.config.ts](../frontend/next.config.ts) now disables that optimizer in both views and leaves sharp out. This removes six npm packages, including the libvips library and its LGPL and MPL inputs. Each image is about 8.5 MB smaller when compressed.

[excluded.json](../release/compliance/excluded.json) records the removal. The [inventory check](../release/notices.py) and the [container check](../release/inside.py) fail if sharp returns. The original records, flags and relinking findings are unchanged and still describe the earlier images. The publication gate was not changed and still exits 2.

## Component inclusion

| Status in rc3 | Of the 198 unknown | Of the 316 flagged | Of all 639 |
| --- | ---: | ---: | ---: |
| Verified present | 9 | 106 | 164 |
| Verified absent | 139 | 154 | 175 |
| Build only | 18 | 24 | 24 |
| Uncertain | 32 | 32 | 32 |
| Not individually assessed, never flagged | – | – | 244 |

**Rust, 173 records.** Cargo resolved the published lock files for `x86_64-unknown-linux-musl` with every feature enabled, which is an upper bound. The compiler commit matches the one AP-10 found in the wheel. See [rust-target-graph.json](release/rust-target-graph.json).

- 103 appear only in the lock file of `stdarch`. Rust's `library/Cargo.toml` excludes that workspace from the standard library.
- 27 are never selected for this target. Examples are WebAssembly and UEFI crates.
- 18 run only on the build machine.
- 25 are in the runtime graph. They stay uncertain because link-time optimization may have dropped them, and the producer kept no link map.

As a check, all 22 Rust records already seen in the binary appear in the runtime graph.

**Next.js and React, 12 records.** A recorder listed every module webpack placed in the browser and server bundles. Every delivered browser file matches it by name, except Next.js's prebuilt polyfills and the runtime file whose order varies. `@vercel/og` and `satori`, the two MPL records, are absent from the files, the module lists and the text of delivered web files. Three experimental React records stay uncertain because related prebuilt files ship.

**CPython, Node.js and native inputs, 13 records.** Shipped build settings and recipes settled six CPython records. The two native records left with libvips. `cpplint.py` is absent. One Python and three Node.js records stay uncertain.

Treat all 32 uncertain components as present. Their notices already ship in both images.

### Records without an individual review

**244 of the 639 records have not been individually reviewed.** The original review flagged 316 records and assessed each one. The other 323 were never flagged.

- For 79 of those 323, presence in rc3 was checked with the package scan and file lists. Their licence terms were not reviewed one by one.
- For the remaining **244**, AP-11 checked neither presence nor licence terms individually. Their original records and notices are carried forward. Five of them list GPL or MPL terms (#44, 45, 48, 80 and 253).

"Verified present" and "verified absent" describe what is in the images. They are not licence approvals. **No part of the 639-record inventory has received professional legal clearance.**

## Relinking and replacement

The production sharp/libvips relink was **not performed**. rc3 avoids the question by not shipping the library. It stays open for any earlier image.

The remaining LGPL system libraries are separate shared files. The replacement path was tested on one of them. A clean Alpine container took `xz` from the source bundle, changed its version string, rebuilt it with its 24 upstream tests passing and installed it into a container made from rc3. Python loaded the changed library and AgentProof still imported. The other libraries use the same mechanism and were not tested one by one.

## Corresponding source

A private source bundle, prepared for review only, holds 325 files for the 27 delivered copyleft records. It includes recipes, patches, install scripts, upstream archives, an index, checksums and rebuild instructions. SHA-256 `652e30c294a790f8fbda1dc830f38cec00bce25b23b8fb8f8b0f00c197882230`.

Still missing are the exact toolchain patches and wheel repair steps for the GCC runtime files inside the pydantic-core and greenlet wheels. No public location or source offer exists.

## Tests

| Check | Result on 22e3a30 |
| --- | --- |
| Python on Windows | 278 passed, 2 skipped (symlinks need extra Windows rights). 88.46% combined coverage |
| Python on Linux, network off | 280 passed, 0 skipped |
| Windows fixture lifecycle | 94 passed, 1 skipped |
| Vitest and Playwright | 86 and 10 passed |
| Lint, types, OpenAPI, migrations | Passed |
| Python and npm dependency audits | No known vulnerabilities |
| Secret scan of the full Git history | No leaks |
| Image vulnerability and secret scan | No matches. The scanner does not yet list Alpine 3.25's support dates |
| Packaged browser flows | 2 passed |
| Persistence, restart, shutdown, write denial, host checks, replay | Passed |

Four first attempts failed because of the local environment, not the code. Three command launchers were missing, and the shell had set `NODE_ENV=production`. All passed when run correctly. Codex's earlier Linux run had two failures because the container had no Git. **Hosted CI has not run on this commit.**

## Render readiness

[render.yaml](../render.yaml) is valid against Render's current schema. With 512 MB and 0.1 CPU, the limits [Render lists for its free plan](https://render.com/docs/compute-plans), the demo answered after 30 seconds and used 87 MB. The supervisor allows its internal API 40 seconds to start, so a slower host could miss that limit. This was a simulation on a laptop, not a hosted test.

## Preservation

The original manifest lists 14,417 files and was not edited or regenerated. Its SHA-256 is still `f6d499afe930bd52e2be1f85c920f13f0e83cebfb81de047a6e1550e5d3be61c`. Every file was hashed again and compared with it.

| Result | Files |
| --- | ---: |
| Unchanged | 14,409 |
| Changed | 8 |
| Missing | 0 |

The eight changed files are tracked source files that this milestone edited on purpose. Their earlier versions remain in Git at `d589eef`.

- `docs/licensing.md`
- `frontend/next.config.ts`
- `release/closure.py`
- `release/compliance/REDISTRIBUTION.md`
- `release/inside.py`
- `release/notices.py`
- `tests/unit/test_compliance.py`
- `tests/unit/test_launch.py`

The first version of this report said seven. It was measured before `docs/licensing.md` was edited. The historical images keep their original IDs.

One mistake was made and corrected. Running `release.notices` replaced an archived notice bundle, because the command always writes to the same place. A byte-identical copy was restored and its original SHA-256 confirmed.

## Exit criteria

| Criterion | Status |
| --- | --- |
| Candidate provenance documented | Met for rc3, with the limits above |
| Inclusion resolved or addressed | Partial. 32 uncertain records are treated as present, and 244 unflagged records have no individual review |
| Production relinking supported by evidence | Not needed for rc3. Not done for earlier images |
| Source obligations fulfilled | Partial. Two wheel toolchain gaps remain |
| Source access established | Not met |
| Professional licensing review | **Missing** |
| Engineering and security tests | Met locally. Hosted CI pending |
| All publication blockers resolved | Not met |

## Next steps

1. Owner approves pushing this branch so hosted CI can run.
2. A qualified professional reviews the [brief](release/licensing-review-brief.md) and the private package.
3. Resolve the findings, choose a source location and update the gate in a reviewed change.
4. Start AP-12 with separate approval for each merge, tag, release, image and deployment.
