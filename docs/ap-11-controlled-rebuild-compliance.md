# AP-11 · Controlled rebuild and compliance closure

**AP-11: PARTIAL. Engineering checks: PASS. Publication clearance: BLOCKED.**

23 December 2026 · branch `codex/ap-11-public` · [draft PR #15](https://github.com/Ankit-builds1/agentproof-ai/pull/15) · started by Codex, completed by Claude Opus 5.6.

AP-11 cannot pass because no qualified open-source licensing professional has reviewed the project. That review is **MISSING**. Nothing was merged, tagged, released, published as an image or deployed. The [22 December report](https://github.com/Ankit-builds1/agentproof-ai/blob/cbcd53aab7bbce35fac38bf43cab5cf630797db9/docs/ap-11-controlled-rebuild-compliance.md) records the earlier state.

**Later work.** The [release-readiness report](release/release-readiness.md) covers what followed: frozen rc4 evidence, supplemental records for `utmps` and `skalibs`, and a newer source archive that also holds the supporting toolchain sources.

## Result

| Question | 22 December | Now |
| --- | --- | --- |
| Records without an individual review | 244 | 0 |
| Components with uncertain inclusion | 32 | 0. 25 are compiled in without traceable code and count as present |
| The five GPL and MPL records | Not checked | Four delivered, one absent |
| Can the shipped Rust library be reproduced? | Not attempted | Yes, byte for byte |
| Can recipients rebuild from the source bundle? | Tested for `xz` only | Yes, for 13 Alpine source packages. Alpine's own GCC packages were not rebuilt |
| Origin of the wheels' GCC libraries | Unknown | Established by checksum for all three. One was also rebuilt from source, byte for byte |
| Demo start at 0.1 CPU | 40-second limit, missed once under load | 180-second limit. About a third faster |
| Qualified licensing review | Missing | **Still missing** |

Machine-readable results are in [ap11-verification.json](release/ap11-verification.json) and [component-reconciliation.json](release/component-reconciliation.json).

## Candidates

rc3 was built from [22e3a30](https://github.com/Ankit-builds1/agentproof-ai/commit/22e3a30ecf320254393fac97d781625686ebccea) and is the image the component review inspected. rc4 was built from [7b9406b](https://github.com/Ankit-builds1/agentproof-ai/commit/7b9406b582456fd83bbb7b38a2fc08a451ea1b58). Both are local and unpublished.

| rc4 | Local product | Read-only demo |
| --- | --- | --- |
| Image index | `9b3f07a2a90400f542233d5f306dd745080286767bbe7aa187daa2833eb445a8` | `2dcd17dfd9284d11a18e1e69641647f47badeef348f68cea8b8600fa9c342b18` |
| Files | 6,941 | 6,853 |

Every file was compared. rc4 adds 1,165 and 1,128 Python bytecode files, longer Alpine notices and a new startup limit. The other differences are Next.js build IDs, per-build keys, the demo snapshot and install logs, which also change between builds of the same commit. Scans list the same 79 and 78 packages with the same versions, so the component findings apply to rc4.

rc4 reused cached layers for steps whose inputs had not changed. GitHub builds both images from a clean checkout on every push. The images are not bit-for-bit reproducible.

## Component review

All 639 original records and all 316 flags are unchanged. Records reviewed in this round keep their earlier result in a `previous` field. A test enforces both.

| Status | Of the 244 | Of the 32 | Of all 639 |
| --- | ---: | ---: | ---: |
| Verified present | 181 | 15 | 360 |
| Verified absent | 40 | 7 | 222 |
| Build only | 7 | 1 | 32 |
| Compiled in, no code found | 16 | 9 | 25 |

**The five GPL and MPL records**

| Record | Finding in both images |
| --- | --- |
| #44, #45, #48 BusyBox 1.38.0-r9, GPL-2.0 | Delivered. The running system uses r13, but the base image layer still holds r9. Publishing an image ships both |
| #80 certifi 2024.8.30, MPL-2.0 | Delivered inside Python's bundled `pip` archive. Two of its five files change only an import path. Source is in the bundle |
| #253 fortanix-sgx-abi, MPL-2.0 | Absent. It is used only for Intel SGX targets |

**How presence was settled**

- **Rust.** `pydantic-core` was rebuilt with the producer's container digest, compiler, flags and tools, as recorded in the public build log. The library and its bundled `libgcc` equal the shipped files. A second build kept debug information. It has the same 4,742 functions by size, and 4,719 have identical instructions. It traces 98% of the machine code to source files. The 25 crates without traceable code may still supply types, macros or data, so count them as present.
- **Node.js.** Symbols, reported versions, build settings and built-in modules of the shipped program.
- **Web files.** Folders, the bundler's module record and a text search of every web file. Five packages without a folder turned out to be inlined.
- **Alpine and pip.** Package databases and file lists of every image layer. All 463 files hidden in lower layers of each image belong to recorded packages.

**Licences of the 244.** Each record names its component in the shipped notices. No recorded licence conflicts with what upstream declares. For 225 records, the component's own upstream licence text was found in the notices. The other 19 had no separate upstream text to compare. One of them, #332 `vex-sdk`, has only a licence name in the notices. It is absent from both images.

These are technical findings. **No part of the inventory has received professional legal clearance.**

### New finding: code inside BusyBox

Alpine links `utmps` 0.1.3.4 and `skalibs` 2.16.0.0 into `/bin/busybox`. Its package database does not say so, and the original inventory missed it. Both use the ISC licence. Their notices are now in both images and their source is in the private bundle. The gate lists this as an open finding on records 10 and 44, so it is stricter than before.

## Corresponding source and recipient test

A clean container with no internet access fetched the private source bundle by link, checked it against the published checksum and verified all 327 files. It then rebuilt 13 Alpine source packages, including both versions of BusyBox, with Alpine's own signed build tools.

| Result against the image | Packages |
| --- | --- |
| All files identical | xz, gdbm, libnsl, pax-utils, ca-certificates, BusyBox r9 and r13 |
| Same machine code. Only a build ID, debug link or build date differs | readline, keyutils, apk-tools, e2fsprogs, gettext, musl |
| Same files, except five account and host files that later steps change | alpine-baselayout |

BusyBox must be built with its tests, because Alpine's test step produces the final program. Without them the program differs from the shipped one. Four network tests and one timezone test failed for both versions in the isolated container, so the test run was set to continue past failures. The resulting programs still equal the shipped files.

Fourteen rebuilt binary packages were then installed in a copy of the rc3 local product. BusyBox and musl itself were not replaced. The new libraries loaded and the product passed its health check.

The bundle now has 344 members, including the `utmps` and `skalibs` sources and the compiler scripts described below. SHA-256 `358c677ae4bb812d62b0acfe65e65243d3cbec1ae14d1272666f563257be3dad`. It is private review material. **No public location or source offer exists.** Alpine's GCC packages were not rebuilt.

## Toolchain provenance

Wheel tools name a bundled library after the first eight digits of its original checksum. That identifies all three GCC files.

| Library | Origin |
| --- | --- |
| `libgcc_s` in pydantic-core | GCC 12.4.0 from the producer's container `sha256:3f1010eb…`. Copied by maturin 1.16.0 with patchelf 0.19.3.0. The repair step was repeated with an identical result |
| `libgcc_s` and `libstdc++` in greenlet | Alpine 3.22 packages 14.2.0-r6. Copied by auditwheel 6.8.2, according to the wheel's own record |

GCC 12.4.0 was then rebuilt offline in the producer's container from the checksummed sources, pinned musl-cross-make revision and recorded settings. All 166 files in the target library folder, including `libgcc_s.so.1`, equal the producer's. The shipped file can therefore be traced from GCC source to the wheel. The bundle holds the GCC source, patches and scripts. The other toolchain sources (binutils, GMP, MPFR, MPC, musl 1.2.5 and kernel headers) are pinned by checksum but not included. The greenlet libraries were matched to Alpine's published packages and were not rebuilt.

BuildKit still marks resolved dependencies as incomplete, and the local builder has no signed identity.

## Startup and Windows failures

**Demo start.** The images shipped no Python bytecode, so each start recompiled every Python module it imported. At 0.1 CPU and under load, this could exceed the supervisor's own 40-second limit. One earlier run exited before it was ready and a retry took 68 seconds. No log of the failed run was kept, so this cause is inferred. Render itself [allows 15 minutes](https://render.com/docs/health-checks) for a deploy to become healthy, so the 40-second limit was ours. rc4 ships bytecode and allows 180 seconds.

| Seconds to ready at 0.1 CPU and 512 MB | rc3 | rc4 |
| --- | --- | --- |
| Laptop, no builds, four alternating runs each | 21, 22, 24, 30 | 13, 14, 15, 17 |
| Laptop during other builds | 50, 68 and one early exit | 35, 39, 65 |
| GitHub runner, three runs with the startup fix | Not measured | 10, 16, 18 |

Bytecode makes the start faster, but a loaded machine can still take over a minute. The longer limit is what prevents the early exit.

**Windows test.** `test_stream_read_failure_after_valid_events_never_yields_a_seal` failed once under load. It allowed five seconds for a new process. With 48 busy processes and eight runs at once, 8 of 40 runs timed out. Normal runs timed out the same way. No interrupted stream was sealed in any of 65 runs, and the code has no path that could seal one. This is a slow-machine effect, not a product fault. Nineteen calls that do not test deadlines now allow 30 seconds. The full suite then passed on Windows during two heavy builds.

## Render readiness

[release/acceptance.py](../release/acceptance.py) automates the read-only checks in the [Render guide](launch/render.md). The container workflow runs it through a local HTTPS edge at 0.1 CPU and 512 MB on every push. All checks passed for rc3, rc4 and the GitHub build. They cover the certificate, read-only page, notices, synthetic history, sample, denied writes and uploads, foreign origins, hidden backend and private data. Tests confirm the script reports injected faults.

[render.yaml](../render.yaml) is valid against Render's schema as downloaded on 23 December. **This is staging evidence for the container, not a hosted result.** The [live demo](release/AGENTPROOF-LIVE-VERIFICATION.md) is a separate static site. Real TLS, routing, build limits and wake-up time can only be checked after an approved deployment. Use the Render guide's remaining manual checks then.

## Tests

| Check | Result |
| --- | --- |
| GitHub checks on [f0118c2](https://github.com/Ankit-builds1/agentproof-ai/commit/f0118c2fee46e1a3548d35bedb7b0ce33ad06f5f), the commit before this report | All seven passed ([quality](https://github.com/Ankit-builds1/agentproof-ai/actions/runs/51266809690), [containers](https://github.com/Ankit-builds1/agentproof-ai/actions/runs/51266809688)) |
| Python | 279 passed and 8 skipped on Windows. Two need symlink rights and six need OpenSSL. All 287 passed on GitHub's Linux runner |
| Image scans of rc4 and the GitHub build | No known vulnerabilities or secrets. The local scan used the database of 22 December |
| Alpine security feed | No installed package is older than a listed fix, where the feed covers it |
| Secret scan of new commits | No leaks |

One push failed the container check because of a misspelled bytecode setting. The next commit fixed it.

## Preservation

The original manifest is unedited, with SHA-256 `f6d499afe930bd52e2be1f85c920f13f0e83cebfb81de047a6e1550e5d3be61c`. All 14,417 files are present. 14,402 are unchanged. The 15 that differ are tracked source files edited on purpose, and Git keeps their earlier versions.

## Exit criteria

| Criterion | Status |
| --- | --- |
| Candidate provenance documented | Met, with the limits above |
| Inclusion resolved or addressed | Met for the 639 records |
| Production relinking | Not needed. rc3 and rc4 contain no sharp or libvips. Open for earlier images |
| Source obligations | Prepared and tested. A reviewer must confirm they are sufficient |
| Source access for recipients | Tested privately. No public location |
| Professional licensing review | **Missing** |
| Engineering and security tests | Met |
| All publication blockers resolved | Not met |

## What remains

1. A qualified professional reviews the [brief](release/licensing-review-brief.md) and the private package.
2. The owner chooses a public source location and offer, based on that review.
3. The findings are resolved and the gate is updated in a reviewed change.
4. AP-12 starts, with separate approval for each merge, tag, release, image and deployment.
