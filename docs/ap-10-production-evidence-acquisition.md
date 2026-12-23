# AP-10 · Targeted production evidence acquisition

**Evidence acquisition — PASS. Historical traceability — PARTIAL. Binary publication — BLOCKED for both images.**

The upstream producers of the Pydantic Core wheel and four npm archives are now identifiable. The archived images contain matching native binaries. Neither the exact Docker input snapshots nor the object-level records needed for the production link were recovered. **No uncertain inclusion was cleared.**

22 December 2026 · [PR #14](https://github.com/Ankit-builds1/agentproof-ai/pull/14) · [checkpoint d589eef](https://github.com/Ankit-builds1/agentproof-ai/commit/d589eef950a7965a03166ed1ee3149d189abf3b7) · Codex setting confirmed by the participant as GPT-6.3 Astra, High reasoning.

The existing branch was `codex/v1-compliance-remediation`. The [AP-09 report](ap-09-production-build-evidence.md) was already present as an untracked file. It remains intact. No duplicate branch, PR or release was created. “Production” here identifies the two historical Linux amd64 exports under review. Their existence does not establish a deployment.

## Decision and next steps

1. Ask the original builders for the two BuildKit records and context snapshots, the CPython 3.12 compiler records and the linuxmusl-x64 linker working directory. Preserve the local Git tree identified in C02 before Git discards unreachable objects.
2. Seek the upstream Next.js packaging and transformation records alongside the two application builds’ module graphs. The upstream tree explains the bytes of all 215 investigated Next files. Only two have verified standalone counterparts at the expected paths in each image.
3. If those records cannot be recovered, **consider a separately authorized controlled rebuild** with clean, immutable contexts, retained compiler inputs and outputs, module maps and a tested replacement of a native dependency. Give the new builds their own identities. Even byte equality would need a documented comparison and would not restore the original build history.

The original [inventory](../release/compliance/components.json) and `.artifacts/closure/compliance.json` retain 639 components, 316 flagged records and 198 uncertain inclusions. The tables cover 46 Cargo, 127 Rust library, two libvips and 12 web assessments. Eleven further assessments remain unchanged outside these four investigations — Python #51, 58, 59, 60, 65, 69, 110 and Node #362, 371, 386, 388. The existing partial source archive `.artifacts/closure/AgentProof-source-inputs-partial.tar` and its 728 distinct inputs across 821 logical references remain the prior checkpoint. AP-10 did not regenerate or certify it.

### Reading the evidence

All paths are repository-relative. **E/** expands to `.artifacts/ap10-evidence/`. These local files are ignored by Git. They include metadata, verification results and filtered job excerpts. Line references count from one in the named excerpt. Do not rely on Git alone to preserve them. **V/** expands to `.artifacts/link-closure/`. **W/** expands to `.artifacts/web-closure/`. Record numbers follow the one-based inventory. Each row inherits the evidence paths and action definitions in its section.

**VERIFIED** covers the stated observation. **PARTIAL** identifies a missing link. **MISSING** means the required material was unavailable in the inspected sources. **Established** means the named artifact was found in the indicated images. **Uncertain** leaves inclusion open. **Not applicable** covers build records or proofs. No dependency was classified as excluded from lack of evidence. The blocker keys follow [release/closure.py](../release/closure.py) — **A** attribution and selected terms, **S** corresponding source and modifications, **R** replacement and relinking, **D** delivery and recipient access. Every blocker remains active where applicable. This is a technical assessment only.

## 1. Rust and Pydantic Core

| ID | Requirement | Image | Existing evidence | New evidence | Status | Inclusion | Remaining action | Blocker |
|---|---|---|---|---|---|---|---|---|
| P01 | #103 Pydantic Core 2.50.5 wheel and ELF | Both | `.artifacts/rust-closure/pydantic-core.whl`, `compare-wheel.py`, `ap08verify-agentproof.so`, `ap08demo.so` in that directory | `E/core-attestation.json`, `E/pyrelease.json`. The signed wheel subject matches the cached file and registry hash. I compared the wheel extension byte for byte against both saved image copies. | VERIFIED | Established | Preserve the verification result alongside the wheel and matched extensions. | S |
| P02 | Producer and upload | Both | P01 and `.artifacts/publication/python/core.tar.gz` | `E/44523393575-jobs.json`, `E/44523393575-jobs-p2.json`, `E/44523393575-art.json`, `E/135569817374-build.txt`. Build, attestation and release jobs succeeded. The overall workflow recorded failure. | VERIFIED | Not applicable | Retain job-level evidence and artifact ID 14528893786. | S |
| P03 | Build declarations at producer commit | Both | `.artifacts/publication/python/core.tar.gz` under `pydantic_core-2.50.5/` | `E/core-Cargo.lock`, `E/core-Cargo.toml`, `E/core-config.toml`, `E/core-build.rs`, `E/core-pyproject.toml` each match the corresponding sdist file byte for byte. | VERIFIED | Not applicable | Keep the five files with the source record. | S |
| P04 | Compiler, runner and release profile | Both | `.artifacts/publication/python/rust.toml`, `release/compliance/rust-evidence.json` | `E/pydantic-ci.yml`, `E/135557549169-build.txt`, `E/135557549169-selected.txt` lines 197–203 and 306–313. Compiler and packaging versions, container digest and ABI recovered. | PARTIAL | Not applicable | Recover Cargo version output, actual target specification, compiler commands, environment overrides and exact sysroot receipt. | S |
| P05 | Cargo selection, build scripts and features | Both | P03 and `.artifacts/publication/python/*.crate` | `E/rust-edges.json` and P04. 88 distinct compiled name/version pairs match the lock, including the root. 32 of the 46 uncertain inputs occur in this multi-ABI job. | PARTIAL | Uncertain | CP below. Recover target-specific features and generated build-script outputs. | A/S |
| P06 | Final CP312 linkage | Both | P01, `.artifacts/launch/ap08verify-agentproof.tar`, `.artifacts/launch/ap08demo.tar` | `E/ap08verify-agentproof-layer-check.json`, `E/ap08demo-layer-check.json` and P02. No relevant Cargo fingerprint, dependency file, final link command, LTO retention record or map recovered. | MISSING | Uncertain | Obtain the original target directory and pre-strip link evidence tied to the shipped ELF. | A/S |
| P07 | Matching Rust 1.100.0 target distribution | Both | `.artifacts/rust-closure/rust-src.tar.xz`, `.artifacts/publication/python/rust.toml` | `E/musl-official.tar.xz`, `E/std.sha256`, `E/sysroot-versioned.json`. Verified release archive and seven exact version-path markers. | VERIFIED | Not applicable | Retain this comparison baseline separately from actual builder evidence. | S |
| P08 | Actual standard-library build and retained members | Both | P07 and `release/compliance/rust-evidence.json` | `E/rust-edges.json`. No original Rust distribution build graph or wheel-specific archive extraction map recovered. | MISSING | Uncertain | ST below. Bind the installed target and crate objects to this extension. | A/S |

### Producer evidence

`gh attestation verify .artifacts/rust-closure/pydantic-core.whl --repo pydantic/pydantic --format json` verified the subject `pydantic_core-2.50.5-cp312-cp312-musllinux_1_1_x86_64.whl` with SHA-256 `3cf575867ecaf89aca440e5a4253d2facf1ca37bab30a4e8c205ec611228126a`. The recorded extension SHA-256 is `1fcb9a8aaeccbebeffef3ad244e1a6df0efa391a3ff2033f371090e087a6aaf4`. The producer is [pydantic/pydantic at 1642a816](https://github.com/pydantic/pydantic/tree/1642a816171707dd8c58da6fff8061a59348402c/pydantic-core), tag `v2.14.4`, [build job](https://github.com/pydantic/pydantic/actions/runs/44523393575/job/135557549169) and [release job](https://github.com/pydantic/pydantic/actions/runs/44523393575/job/135569817374).

The job pulled `ghcr.io/rust-cross/rust-musl-cross:x86_64-musl` at `sha256:3f1010eb48311dfde5d51f011163451940af34bd317355c4a8652ce6b4b61051`. It installed stable `x86_64-unknown-linux-gnu` rustc 1.100.0 (`0ef1bc386`, matching distribution revision `0ef1bc386059596dada8fb65b50425aab2ea637a`). The distribution manifest lists Cargo package version `0.101.0 (3acc79c0c 2026-11-05)`. No direct `cargo -V` result was recovered. Maturin 1.16.0 used `--release --out dist` for multiple interpreters with target `x86_64` and `musllinux_1_1`. The CP312 step resolves libgcc under `x86_64-unknown-linux-musl`. The host and target differ.

The release profile requests fat LTO, one codegen unit and stripping. Non-Wasm configuration requests frame pointers unless compiler environment settings override it. `build.rs` probes PyO3 and coverage configuration, checks profile-use flags and exports the profile. Examples of declared features include PyO3 `num-bigint`, `py-clone` and `smallvec`, serde `derive`, jiter `python` and hashbrown `inline-more` with defaults off. The job excerpt records fresh CP312 compilations of pyo3-ffi, pyo3, jiter and pydantic-core after CP311. The 32 flagged matches occurred earlier in the shared job. Neither reuse nor object retention is identifiable per ABI.

The first transfer `E/std-musl.tar.xz` failed the checksum and was excluded from analysis. The direct-to-file retry `E/musl-official.tar.xz` was 41,027,908 bytes and matched both the [published checksum](https://static.rust-lang.org/dist/2026-11-12/rust-std-1.100.0-x86_64-unknown-linux-musl.tar.xz.sha256) and the existing target manifest at SHA-256 `9d5211bc7b40195f9700a6f9133831832a32f50d0e2a2c0ae8af801e7656de5c`. The versioned scan checked 69 rlib, rmeta, archive and object members for literal `/crate-version/` paths. Only #229, 254, 257, 261, 276, 307 and 308 matched. Filename-only matches in the exploratory `E/sysroot-markers.json` are ambiguous across versions and were discarded.

## 2. Native packages and relinking

For each targeted npm archive, I compared SHA-512 against both registry attestation subjects, then verified the SLSA bundle with `gh attestation verify <archive> --digest-alg sha512 --repo <producer> --bundle <bundle> --format json`. Four separate verifications succeeded. The default SHA-256 invocation did not verify these SHA-512 subjects. Transient verifier initialization failures cleared on sequential retry. No verification check was disabled.

For each stem in the next table, `E/<stem>-registry.json`, `-attest.json`, `-bundle.json` and `-verified.json` hold the registry metadata, statements, SLSA bundle and verification result. `release/compliance/additional-sources.json` maps the npm path to `W/sha256/<sha256>`. The comparisons use `W/local.json` and `W/demo.json`. The signed statements identify the npm packages and producer runs. They do not authenticate the downstream Docker builds.

| ID | Requirement and stem | Image | Existing evidence | New evidence | Status | Inclusion | Remaining action | Blocker |
|---|---|---|---|---|---|---|---|---|
| V01 | #457 `sharp` 0.35.6 | Both | `frontend/package-lock.json`, `npm/sharp/-/sharp-0.35.6.tgz` in the map | `E/sharp-verified.json` pins [sharp run, attempt 2](https://github.com/lovell/sharp/actions/runs/46176986882/attempts/2). Runtime version recorded in `release/compliance/native-relink.md`. | VERIFIED | Established | Retain producer proof with the package. | S |
| V02 | #417 `sharp-linuxmusl-x64` 0.35.6 | Both | Map key `npm/@img/sharp-linuxmusl-x64/-/sharp-linuxmusl-x64-0.35.6.tgz` | `E/sharp-linuxmusl-x64-verified.json`, `E/141082356817-details.txt`, `E/141082356817-selected.txt`. Addon bytes match both inventories. | VERIFIED | Established | Preserve the native addon and signing record together. | S/R |
| V03 | #416 `sharp-libvips-linuxmusl-x64` 1.3.5 | Both | Map key `npm/@img/sharp-libvips-linuxmusl-x64/-/sharp-libvips-linuxmusl-x64-1.3.5.tgz` | `E/sharp-libvips-linuxmusl-x64-verified.json`, `E/vips-release.json`, `E/vips-workspace-check.json`. Release workspace, npm package and images agree on the shared library. | VERIFIED | Established | Preserve the shared object identity with the matching workspace. | S/R |
| V04 | Producer recipe and tools | Both | `V/platforms/linuxmusl-x64/Dockerfile`, `V/build/posix.sh`, `V/versions.properties` | `E/vips-tree.json` matches all 66 upstream blobs in the recovered checkout. `E/141002614051-selected.txt` and `-details.txt` recover builder and tool versions. | PARTIAL | Not applicable | Obtain exact APK index and installation receipts, complete environment and generated build files for both native jobs. | S/R |
| V05 | Native inputs and changes | Both | `release/compliance/source-map.json` → `sharp_libvips`, `.artifacts/launch-sources/vips/<key>` | All 33 keys have files. Workspace `versions.json` matches npm. The build log shows patch applications. | PARTIAL | Uncertain | Recover producer download digests, patched trees and post-update Cargo resolution. Match each input to the archived build. | A/S/R |
| V620 | #620 FriBidi 1.0.18 | Both | V05 `fribidi`, `release/compliance/native-relink.md` | V04 excerpt lines 1398–1443 show compilation and static archive creation. The log records dependency detection and a 153,746-byte `libfribidi.a`. | PARTIAL | Uncertain | Identify selected archive members and retained code in the final link. | A/S/R |
| V631 | #631 proxy-libintl 0.5 | Both | V05 `proxy_libintl`, `V/build/posix.sh` line 131 | V04 excerpt lines 349–363 show `libintl.c.o` compiled into `libintl.a`, later listed at 8,756 bytes. Meson reports project version 1 while the recipe and workspace identify 0.5. | PARTIAL | Uncertain | Correlate the exact source hash and generated project version, then trace member selection. | A/S/R |
| V06 | Original musl relink kit | Both | V03–V05, `V/proof/` | `E/46152652527-art.json` and `E/46176986882-art.json` list zero retained artifacts. `E/vips-workspace.tar.xz` has six target files and no target static archives or object files. | MISSING | Not applicable | Recover the original objects or equivalent complete rebuild inputs, response files, linker arguments, archive order, link map and unstripped output. | S/R |
| V07 | Production replacement test | Both | `release/compliance/native-relink.md`, `V/proof/` | Existing modified-libexif test uses a separate diagnostic caller. No production sharp replacement result recovered. | MISSING | Not applicable | With separate authorization, substitute a modified library, relink the actual chain and verify both modes with the real addon. Record recipient instructions and hashes. | R/D |
| W01 | #445 `next` 16.5.2 | Both | Map key `npm/next/-/next-16.5.2.tgz`, `release/compliance/web-evidence.json` | `E/next-verified.json` binds [Next publication](https://github.com/vercel/next.js/actions/runs/49606969123/attempts/1) to the tagged source. See section 4. | VERIFIED | Established | Preserve this package-level proof separately from module attribution. | S |

The [sharp addon job](https://github.com/lovell/sharp/actions/runs/46176986882/job/141082356817) at `7fc8ce09e7ec0f57555ab6dec4f47a0a85a4dea7` used Node 22.16.0 and node-gyp 12.4.0. It fetched Node headers, compiled C++ objects and linked `sharp-linuxmusl-x64-0.35.6.node`. Its SHA-256 in the npm package and both inventories is `bd53a1b6d739499ba9ec910c266406e954645cb53d159d09c795ac3b0426d76d`. The upstream artifact ID was 15276112914.

The [libvips build](https://github.com/lovell/sharp-libvips/actions/runs/46152652527/job/141002614051) and [publication](https://github.com/lovell/sharp-libvips/actions/runs/46152652527/job/141014183880) correspond to `2f980c03e4bdb18da89c4761bfd9828d6b4dd158`. The log resolves Alpine 3.20 to `sha256:d9e853e87e55526f6b2917df91a2115c36dd7c696a35be12163d44e6e2a4b6bc`. It shows GCC 13.2.1_git20240309, ld.bfd 2.42, Rust 1.102.0-nightly (`c82ce1563`), cargo-c 0.10.28+cargo-0.101.0 and Meson 1.12.1. The recipe sets `PLATFORM=linuxmusl-x64`, `FLAGS=-march=nehalem`, static pkg-config, `--cross-file=/root/meson.ini` and Rust flags `-Zlocation-detail=none -Zfmt-debug=none`. `cargo update --workspace` is a further unresolved input.

The 28 workspace versions were aom 3.15.3, archive 3.8.11, cairo 1.18.6, cgif 0.5.4, exif 0.6.26, expat 2.11.0, ffi 3.8.2, fontconfig 2.18.4, freetype 2.15.0, fribidi 1.0.18, glib 2.91.0, harfbuzz 15.2.0, heif 1.23.7, highway 1.4.0, imagequant 2.4.1, lcms 2.20, mozjpeg 0826579, pango 1.58.2, pixman 0.46.4, png 1.6.59, proxy-libintl 0.5, rsvg 2.63.4, tiff 4.7.2, uhdr 2.0.2, vips 8.18.8, webp 1.6.0, xml2 2.15.4 and zlib-ng 2.3.3. V05 also records the producer archive and patches `patch-155`, `patch-209`, `patch-370` and `patch-382` for GLib, mozjpeg, Ultra HDR and vips. Those cached source checksums do not prove the producer fetched identical bytes.

`V/build/posix.sh` lines 381–406 apply the C++ build change, set release optimization and stripping, disable modules and selected codecs, and pass `-Bsymbolic-functions`, a generated version script and archive exclusions. `vips.map` controls symbol visibility. It does not record which objects linked. The job logs the final Ninja link step and upload 15267167603. The workflow `E/sharp-libvips-ci.yml` sets one-day retention for build tarballs.

The [upstream workspace](https://github.com/lovell/sharp-libvips/releases/tag/v1.3.5) was 87,536,520 bytes and matched its published SHA-256 `95b67a8127b84d3d2955cfe64cda1e72914ad6e9b9b79fc62ab0933721ce7fb4`. All 28 static libraries and 29 pkg-config files found there reside under `dev-wasm32/`. The linuxmusl-x64 library `lib/libvips-cpp.so.8.18.8` matches SHA-256 `1ab2bcc62a89a65eafc43b0aeb41a59719f57a238d2f904c1d102e708c0fe57a`. The remaining materials are insufficient to reproduce production linking.

## 3. Historical build contexts

**L** is `.artifacts/launch/ap08verify-agentproof.tar` and **D** is `.artifacts/launch/ap08demo.tar` in this section. The exact indexes, configs, BuildKit blobs and platform manifests are recorded in [AP-09 §1](ap-09-production-build-evidence.md) and the indexes in `codex-evidence/07-ship/launch-alpine.json`. AP-10 checked the following platform subjects.

- Local `2da91a70173c724a1ad2944a92199df489c6c78512a12136e2a404e05ba75ef4`. Invocation `ys2wljrlarljmfpo4l5t94dvz`.
- Demo `6cf43ee18bb87e3eeb7a77011201dfe3ed6f778c1d44bc01cf20b96222592ac8`. Invocation `ickaptogetf6r95tec02tld1m`.

| ID | Requirement | Image | Existing evidence | New evidence | Status | Inclusion | Remaining action | Blocker |
|---|---|---|---|---|---|---|---|---|
| C01 | Archived subject identity | Both | L and D, `index.json` and `blobs/sha256/` | Each attestation manifest subject and statement subject again matched its own platform descriptor. Layer checks are recorded under C03 and C04. | VERIFIED | Established | Keep separate identities and preserve exports. | S |
| C02 | Candidate Git snapshot | Both | `.git/objects/`, `.git/logs/HEAD`, `.dockerignore`, `Dockerfile` | `E/candidate-tree.json` records paths, modes and blob IDs from unreachable tree `02a05d8ee10a90ff0da137ad56fd9627ac7c49b1`. Both discrepant blobs coexist there. | PARTIAL | Not applicable | Obtain an authenticated invocation-to-context match. Preserve the tree inventory independently of Git garbage collection. | S/A |
| C03 | Contents matching the candidate | Local | L, `README.md`, `frontend/public/third-party-notices.txt` | `E/ap08verify-agentproof-layer-check.json`. Of 52 mapped files or bodies, five matched after the stated extraction and 47 required CRLF normalization. Zero mismatches. | VERIFIED | Established | Retain the path-level comparisons. Resolve context identity through C05. | S/A |
| C04 | Contents matching the candidate | Demo | D, `release/demo_api.py`, `release/start.py`, `frontend/public/` | `E/ap08demo-layer-check.json`. Four exact matches and four after CRLF normalization. Zero mismatches. Seed-stage README cannot be read from this runtime. | VERIFIED | Established | Recover original seed inputs and intermediate outputs under C05. | S/A |
| C05 | Exact contexts, dirty state and generated inputs | Both | L and D, `.dockerignore`, `Dockerfile`, `release/seed.py` | Neither the layer checks nor the Git objects bind a full input tree to either invocation. No original context archive, complete intermediate snapshot or exported BuildKit history recovered. Docker Desktop’s engine was unavailable. | MISSING | Not applicable | Query the original builder by invocation ID if retained. Recover context digest, file list and bytes, modes, normalization, ignored inputs, command, environment, seed record and cache metadata for each. | S/A |
| C06 | Hosted CI correspondence | Both | `.github/workflows/containers.yml`, `docs/ap-09-production-build-evidence.md` | [PR #13 job](https://github.com/Ankit-builds1/agentproof-ai/actions/runs/51025040177/job/157534402245) and [PR #14 job](https://github.com/Ankit-builds1/agentproof-ai/actions/runs/51093935121/job/157770973702) identify separate checkout and image IDs. No retained CI export links these jobs to L or D. | PARTIAL | Not applicable | Locate a contemporaneous build record naming the archived descriptors. Keep hosted test identities separate. | S |
| C07 | Runtime and web stages | Both | `Dockerfile`, `frontend/package-lock.json`, `uv.lock` | C03–C04 include selected settings from `required-server-files.json`. Both report standalone output, `.next` and browser production maps disabled. The only matching object-file hit in each layer scan was Python’s unrelated `python.o`. | VERIFIED | Established | Keep generated settings with the build IDs. Recover bundler outputs per W02. | S |
| C08 | Original build records delivered to recipients | Both | `release/compliance/SOURCES.md`, `.artifacts/closure/AgentProof-source-inputs-partial.tar` | AP-10 evidence is local. No verified complete recipient package is available. | MISSING | Not applicable | After technical and licensing review, verify access to the exact source, notices, build and replacement materials for each approved artifact. | D |

`git fsck --no-reflogs --unreachable --no-progress` reported 16 trees and 32 blobs. The recovered 260-path tree contains `93d93c402b1f63d0a4ac36876062a6449940c546` (1,032,459-byte notices) and `a5024b9c1f884e6f90c61b1908624f0d2178eab1` (5,540-byte README). These are the Git blobs matching local layer 11 and the normalized project METADATA body in layer 13. At `e3720a81ac9891b7b87f432c425eb22cf0226491` both differ. `git diff --name-only 02a05d8 89bc7dd` shows no differences in the inspected Docker input paths. The tree inventory records object identifiers, not a copy of all file contents.

The local reflog places `e3720a8` at 04:51:00 UTC on 22 December. Local build 04:52:50–04:54:34 spans the `b30e54ae4f6a9150d11a233a1eb149345390fcdd` commit at 04:54:26. The demo records that latter revision and ran 04:54:39–04:56:26. Both builds predate `89bc7dd` at 09:41:36. This chronology is consistent with uncommitted inputs. A tree has no trustworthy build timestamp, and neither revision is retroactively reassigned.

The comparison matched known source paths to Git blob IDs, including installed local Python sources, migrations, runtime scripts, notices and public files. It normalized the METADATA body before comparison and checked other files in raw form first. It cannot account for files that were transformed, discarded or never copied. The `web` stage runs npm ci using the Node 24 Alpine 3.25 pin and sets `AGENTPROOF_CONTAINER=1` and `NEXT_TELEMETRY_DISABLED=1`. The two web stages run offline with `AGENTPROOF_MODE=local` or `demo`. The Python 3.12 Alpine 3.25 runtime copies Node and standalone output. Local installs the product environment. Demo copies the deps environment and generated seed files. The upstream native compilers described in section 2 did not run in those application stages according to this recipe.

## 4. Next.js source correspondence

| ID | Requirement | Image | Existing evidence | New evidence | Status | Inclusion | Remaining action | Blocker |
|---|---|---|---|---|---|---|---|---|
| W02 | Application module graph | Both | `W/local.json`, `W/demo.json`, `docs/ap-09-production-build-evidence.md` | C07, `E/next-blobs.json`. Two matched standalone files per image. The previous 16 NFT traces and 558 raw paths per image cannot map optimized modules to source. | MISSING | Uncertain | Recover separate server and client maps, chunk/module graphs, stats, tree-shaking and traced assets for `ksDu1BvPZFhdKslhCz4c5` and `qg63cln4VjEhV6uW69CTk`. | A/S |
| W03 | Vendored files in the Next distribution | Both | W01 and `release/compliance/web-evidence.json` | `E/next-compiled-tree.json`, `E/next-blobs.json`. All 215 investigated npm files match Git blobs at the verified tag. | VERIFIED | Not applicable | Keep the exact tagged vendored bytes and the per-file comparison. | S |
| W04 | Standalone Babel bundle and metadata | Both | `W/local.json`, `W/demo.json` | W03 identifies `babel-packages/packages-bundle.js` and `babel-packages/package.json` by exact bytes in both. The bundle contains 13 `@babel/core` strings and no literal `7.26.10`. | VERIFIED | Established | Trace the constituent code separately under N485. | A/S |
| W05 | Original OG source modifications | Both | `W/patch/dist/index.node.js`, `W/patch/dist/index.edge.js`, `W/extras.json` | `E/next-index.node.js`, `E/next-index.edge.js`, `E/next-taskfile.js`. Both tag files match the package exactly. Patched candidate files still differ. | PARTIAL | Uncertain | OG below. Obtain generator inputs and exact patch history for both entry points. | A/S |

The [Next source tree](https://github.com/vercel/next.js/tree/48b4194cf6864e85853d656e8f0a12ad090726bc/packages/next/src/compiled) supplied a non-truncated recursive tree. For each selected file under `package/dist/compiled/` I compared its Git blob ID against the same relative path there, then compared its SHA-256 to the image inventories under `/srv/web/node_modules/next/dist/compiled/`. The 215 paths count the nested satori directory only once. A zero in the last comparison cannot exclude code copied elsewhere, bundled or transformed.

For every row **W<number>** in the Prior column points to that record in `release/compliance/web-evidence.json` and `release/compliance/additional-sources.json` → `candidates/<number>/` → `W/sha256/<sha256>`. The candidate name and version come from its own archive metadata. New comparisons are keyed by the same number in `E/next-candidates.json`, `E/next-alias.json` and `E/next-blobs.json`. **Tag** counts files matching the Next commit, **Raw** counts files byte-identical to any file in the candidate package, **Alias** counts additional matches after import substitutions, **Other JS** counts still-unmatched JavaScript files. Raw includes licences, types and assets. Remaining non-JavaScript differences are outside the Other JS column. **L/D** counts standalone matches in local/demo.

| ID | Upstream candidate | Image | Prior | Tag | Raw | Alias | Other JS | Image files L/D | Status | Inclusion | Action | Blocker |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| N476 | `@vercel/og@1.0.1` | Both | W476 | 10 | 4 | 0 | 2 | 0/0 | PARTIAL | Uncertain | OG | A/S |
| N485 | `@babel/core@7.26.10` | Both | W485 | 2 | 0 | 0 | 1 | 2/2 | PARTIAL | Uncertain | BA | A/S |
| N489 | `busboy@1.6.0` | Both | W489 | 3 | 1 | 0 | 1 | 0/0 | PARTIAL | Uncertain | NC | A/S |
| N562 | `react@0.0.0-experimental-89d7b2b4-20261123` | Both | W562 | 26 | 16 | 9 | 0 | 0/0 | PARTIAL | Uncertain | RE | A/S |
| N565 | `react-server-dom-turbopack@19.3.0-canary-89d7b2b4-20261123` | Both | W565 | 27 | 18 | 0 | 8 | 0/0 | PARTIAL | Uncertain | RE | A/S |
| N566 | `react-server-dom-turbopack@0.0.0-experimental-89d7b2b4-20261123` | Both | W566 | 27 | 18 | 0 | 8 | 0/0 | PARTIAL | Uncertain | RE | A/S |
| N567 | `react-server-dom-webpack@19.3.0-canary-89d7b2b4-20261123` | Both | W567 | 31 | 22 | 0 | 8 | 0/0 | PARTIAL | Uncertain | RE | A/S |
| N568 | `react-server-dom-webpack@0.0.0-experimental-89d7b2b4-20261123` | Both | W568 | 31 | 22 | 0 | 8 | 0/0 | PARTIAL | Uncertain | RE | A/S |
| N572 | `scheduler@0.28.0-canary-89d7b2b4-20261123` | Both | W572 | 14 | 13 | 0 | 0 | 0/0 | PARTIAL | Uncertain | RE | A/S |
| N573 | `scheduler@0.0.0-experimental-89d7b2b4-20261123` | Both | W573 | 14 | 13 | 0 | 0 | 0/0 | PARTIAL | Uncertain | RE | A/S |
| N603 | `webpack@5.98.0` | Both | W603 | 28 | 5 | 0 | 21 | 0/0 | PARTIAL | Uncertain | NC | A/S |
| N610 | `satori@0.29.0` | Both | W610 | 2 | 2 | 0 | 0 | 0/0 | PARTIAL | Uncertain | OG | A/S |

Remaining actions for each row include W02 and the following specific checks.

- **OG** — `copy_vercel_og` copies built JavaScript and assets, rewrites type imports and generates metadata. Patched node and edge candidates are 836,300 and 737,754 bytes versus 837,359 and 738,910 in the tag. At zero-based offsets 1,471 and 1,475 the candidates reference tiny-inflate where the tagged files reference escape-html. Recover the exact upstream generation and patch sequence. Both satori files match 0.29.0 types and licence. Establish embedded implementation separately. A path marker cannot prove that implementation reached either image.
- **BA** — Recover the module list, external references, source map and inputs used to build `src/bundles/babel/packages-bundle.js`. Prove which @babel/core version and portions survived before assigning attribution.
- **NC** — Use the exact `ncc_busboy` or webpack bundle tasks in `E/next-taskfile.js` and `E/next-taskfile-ncc.js`. Obtain their resolved dependency trees, externals and pre-minification source mappings.
- **RE** — `copy_vendor_react` rewrites package metadata and imports. Substitution of React, React DOM and scheduler imports with Next compiled paths and the experimental suffix reproduced nine React files byte for byte. Scheduler JavaScript matched directly. Obtain the RSC identifier rewrites and printed syntax trees for both bundlers and channels. Check every transformed output against the matching candidate and application module graph.

## 5. Individual Rust assessments

Each row reports one original flag. Existing evidence is in `release/compliance/rust-evidence.json` under the numeric part of the ID and the following lock and crate locations.

- **P** — `.artifacts/publication/python/core.lock`, `core.toml` and `<crate>-<version>.crate` in that directory. P03 supplies the matching producer files.
- **L** — `.artifacts/rust-closure/rust-src.tar.xz` → `lib/rustlib/src/rust/library/Cargo.lock`.
- **A** in the Prior column — the same archive → `lib/rustlib/src/rust/library/stdarch/Cargo.lock`. Both library groups use `.artifacts/rust-closure/<crate>-<version>.crate`. L+A marks a lock overlap, counted once in L. The prior split remains 23 L and 104 A.

**New evidence** is `E/rust-edges.json` by numeric ID. For all 173 records, the name, version and recorded checksum match a lock entry. For each entry an incoming lock edge was cross-checked against a dependency declaration in its parent’s Cargo.toml, including renamed dependencies. The table shows one parent as a witness, with other matches in the JSON. This demonstrates a declaration by name and a locked version. The parent might itself be inactive. `n` means normal, `b` build, `d` development, `cfg` conditional and a trailing `?` in a declaration optional. A slash lists multiple declarations.

**Selected** means observed Cargo selection within the named build scope. `Job L…` gives the compilation line in `E/135557549169-selected.txt`. **Job, ?** records compilation in the producer job but leaves the target unit and CP312 reuse open. **Host PM** is a procedural macro compilation observed in the job. Its host role leaves any generated target code untraced. **Kit, ?** marks a versioned path in the matching distribution per `E/sysroot-versioned.json`. This is weaker than a target build receipt. A standalone **?** means insufficient evidence at that step. Linked and Present refer to attribution of that crate to the shipped extension and final images. No negative conclusion follows from a missing path or log entry.

- **CP** — Retrieve the CP312 Cargo unit and feature graph, target-filtered metadata, build script outputs, `.fingerprint`, dependency files, exact rustc and linker invocations, object/bitcode and post-LTO map. Match them to P01. For host tools trace generated output independently.
- **ST** — Match the installed target receipt to the distribution, obtain the Rust library and stdarch build graphs with target features, then trace extracted members through the CP312 link and stripping. For overlapping locks check each origin.

### Pydantic Core · 46

| ID | Crate and version | Image | Prior | Manifest parent · kind | Selected | Compiled for target | Linked | Present | Status | Inclusion | Action | Blocker |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R117 | `arrayvec-0.7.8` | Both | P | `speedate-0.18.0` n | Job L284 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R118 | `autocfg-1.3.0` | Both | P | `num-traits-0.2.19` b | Job L214 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R120 | `bitflags-2.9.1` | Both | P | `wit-bindgen-rt-0.39.0` n? | ? | ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R122 | `bumpalo-3.19.0` | Both | P | `wasm-bindgen-backend-0.2.100` n | ? | ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R123 | `cfg-if-1.0.0` | Both | P | `ahash-0.8.12` n | Job L245 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R124 | `displaydoc-0.2.5` | Both | P | `icu_collections-1.5.0` n | Job L252 | Host PM | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R125 | `enum_dispatch-0.3.13` | Both | P | `pydantic-core-2.50.5` n | Job L286 | Host PM | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R126 | `equivalent-1.0.3` | Both | P | `indexmap-2.14.0` n | Job L283 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R128 | `form_urlencoded-1.2.2` | Both | P | `url-2.5.8` n | Job L278 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R130 | `getrandom-0.3.3` | Both | P | `ahash-0.8.12` n? | Job L227 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R132 | `heck-0.5.0` | Both | P | `pyo3-macros-backend-0.30.1` n | Job L213 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R145 | `idna_adapter-1.2.0` | Both | P | `idna-1.1.0` n | Job L273 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R147 | `itoa-1.0.11` | Both | P | `serde_json-1.0.151` n | Job L282 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R149 | `js-sys-0.3.77` | Both | P | `uuid-1.23.4` cfgn? | ? | ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R151 | `lexical-parse-integer-1.0.6` | Both | P | `lexical-parse-float-1.0.6` n | Job L238 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R152 | `lexical-util-1.0.7` | Both | P | `lexical-parse-float-1.0.6` n | Job L234 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R153 | `libc-0.2.185` | Both | P | `getrandom-0.3.3` cfgn | Job L215 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R155 | `log-0.4.27` | Both | P | `wasm-bindgen-backend-0.2.100` n | ? | ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R160 | `num-traits-0.2.19` | Both | P | `jiter-0.19.0` n | Job L217 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R163 | `portable-atomic-1.6.0` | Both | P | `pyo3-0.30.1` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R164 | `proc-macro2-1.0.107` | Both | P | `displaydoc-0.2.5` n | Job L206 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R166 | `pyo3-build-config-0.30.1` | Both | P | `jiter-0.19.0` b? | Job L216 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R168 | `pyo3-macros-0.30.1` | Both | P | `pyo3-0.30.1` n? | Job L263 | Host PM | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R169 | `pyo3-macros-backend-0.30.1` | Both | P | `pyo3-macros-0.30.1` n | Job L226 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R170 | `quote-1.0.44` | Both | P | `displaydoc-0.2.5` n | Job L207 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R171 | `r-efi-5.2.0` | Both | P | `getrandom-0.3.3` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R176 | `serde-1.0.229` | Both | P | `pydantic-core-2.50.5` n | Job L269 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R177 | `serde_core-1.0.229` | Both | P | `serde-1.0.229` n | Job L231 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R178 | `serde_derive-1.0.229` | Both | P | `serde-1.0.229` n? | Job L280 | Host PM | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R182 | `stable_deref_trait-1.2.0` | Both | P | `icu_provider-1.5.0` n | Job L210 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R185 | `syn-2.0.82` | Both | P | `displaydoc-0.2.5` n | Job L220 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R186 | `syn-3.0.6` | Both | P | `pyo3-macros-0.30.1` n | Job L221 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R191 | `unicode-ident-1.0.12` | Both | P | `proc-macro2-1.0.107` n | Job L208 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R193 | `utf16_iter-1.0.5` | Both | P | `icu_normalizer-1.5.0` n | Job L229 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R194 | `utf8_iter-1.0.4` | Both | P | `icu_normalizer-1.5.0` n | Job L232 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R196 | `version_check-0.9.5` | Both | P | `ahash-0.8.12` b | Job L219 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R197 | `wasi-0.14.2+wasi-0.2.4` | Both | P | `getrandom-0.3.3` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R198 | `wasm-bindgen-0.2.100` | Both | P | `js-sys-0.3.77` n | ? | ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R199 | `wasm-bindgen-backend-0.2.100` | Both | P | `wasm-bindgen-macro-support-0.2.100` n | ? | ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R200 | `wasm-bindgen-macro-0.2.100` | Both | P | `wasm-bindgen-0.2.100` n | ? | ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R201 | `wasm-bindgen-macro-support-0.2.100` | Both | P | `wasm-bindgen-macro-0.2.100` n | ? | ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R202 | `wasm-bindgen-shared-0.2.100` | Both | P | `wasm-bindgen-backend-0.2.100` n | ? | ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R203 | `wit-bindgen-rt-0.39.0` | Both | P | `wasi-0.14.2+wasi-0.2.4` n | ? | ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R204 | `write16-1.0.0` | Both | P | `icu_normalizer-1.5.0` d/n | Job L233 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R209 | `zerocopy-0.8.25` | Both | P | `ahash-0.8.12` n | Job L235 | Job, ? | ? | ? | PARTIAL | Uncertain | CP | A/S |
| R210 | `zerocopy-derive-0.8.25` | Both | P | `zerocopy-0.8.25` cfgn/d/n? | ? | ? | ? | ? | PARTIAL | Uncertain | CP | A/S |

### Rust library and stdarch · 127

| ID | Crate and version | Image | Prior | Manifest parent · kind | Selected | Compiled for target | Linked | Present | Status | Inclusion | Action | Blocker |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R217 | `aho-corasick-1.1.4` | Both | A | `regex-1.12.3` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R218 | `anstream-1.0.0` | Both | A | `clap_builder-4.6.0` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R219 | `anstyle-1.0.14` | Both | A | `anstream-1.0.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R220 | `anstyle-parse-1.0.0` | Both | A | `anstream-1.0.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R221 | `anstyle-query-1.1.5` | Both | A | `anstream-1.0.0` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R222 | `anstyle-wincon-3.0.11` | Both | A | `anstream-1.0.0` cfgn? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R223 | `anyhow-1.0.102` | Both | A | `wasm-metadata-0.244.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R224 | `autocfg-1.5.0` | Both | A | `indexmap-1.9.3` b | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R225 | `bitflags-2.11.0` | Both | A | `rustix-1.1.4` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R226 | `bstr-1.13.1` | Both | A | `similar-3.2.0` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R227 | `cc-1.2.59` | Both | A | `stdarch-test-0.1.0` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R228 | `cc-1.4.3` | Both | L | `compiler_builtins-0.1.160` b? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R229 | `cfg-if-1.0.4` | Both | L+A | `dlmalloc-0.2.14` n | ? | Kit, ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R230 | `clap-4.6.0` | Both | A | `intrinsic-test-0.1.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R231 | `clap_builder-4.6.0` | Both | A | `clap-4.6.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R232 | `clap_derive-4.6.0` | Both | A | `clap-4.6.0` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R233 | `clap_lex-1.1.0` | Both | A | `clap_builder-4.6.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R234 | `colorchoice-1.0.5` | Both | A | `anstream-1.0.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R235 | `crossbeam-deque-0.8.6` | Both | A | `rayon-core-1.13.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R236 | `crossbeam-epoch-0.9.18` | Both | A | `crossbeam-deque-0.8.6` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R237 | `crossbeam-utils-0.8.21` | Both | A | `crossbeam-deque-0.8.6` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R241 | `dlmalloc-0.2.14` | Both | L | `std-0.0.0` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R242 | `either-1.15.0` | Both | A | `itertools-0.15.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R243 | `env_filter-1.0.1` | Both | A | `env_logger-0.11.10` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R244 | `env_logger-0.10.2` | Both | A | `pretty_env_logger-0.5.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R245 | `env_logger-0.11.10` | Both | A | `quickcheck-1.1.0` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R246 | `equivalent-1.0.2` | Both | A | `indexmap-2.13.1` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R247 | `errno-0.3.14` | Both | A | `rustix-1.1.4` cfgn/cfgn?/d | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R248 | `fastrand-2.4.1` | Both | A | `tempfile-3.27.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R249 | `find-msvc-tools-0.1.11` | Both | L | `cc-1.4.3` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R250 | `find-msvc-tools-0.1.9` | Both | A | `cc-1.2.59` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R254 | `getopts-0.2.24` | Both | L | `test-0.0.0` n | ? | Kit, ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R255 | `getrandom-0.3.4` | Both | A | `rand_core-0.9.5` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R256 | `getrandom-0.4.2` | Both | A | `rand-0.10.1` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R257 | `gimli-0.34.0` | Both | L | `addr2line-0.27.1` n | ? | Kit, ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R258 | `hashbrown-0.12.3` | Both | A | `indexmap-1.9.3` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R259 | `hashbrown-0.15.5` | Both | A | `wasmparser-0.244.0` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R260 | `hashbrown-0.16.1` | Both | A | `indexmap-2.13.1` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R261 | `hashbrown-0.17.1` | Both | L | `std-0.0.0` n | ? | Kit, ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R262 | `heck-0.5.0` | Both | A | `clap_derive-4.6.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R263 | `hermit-abi-0.5.2` | Both | A | `is-terminal-0.4.17` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R264 | `hermit-abi-0.5.3` | Both | L | `std-0.0.0` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R265 | `humantime-2.3.0` | Both | A | `env_logger-0.10.2` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R266 | `id-arena-2.3.0` | Both | A | `wit-parser-0.244.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R267 | `ident_case-1.0.1` | Both | A | `darling_core-0.23.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R268 | `indexmap-1.9.3` | Both | A | `serde_yaml-0.8.26` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R269 | `indexmap-2.13.1` | Both | A | `wasm-metadata-0.244.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R271 | `is_terminal_polyfill-1.70.2` | Both | A | `anstream-1.0.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R272 | `itertools-0.15.0` | Both | A | `intrinsic-test-0.1.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R273 | `itoa-1.0.18` | Both | A | `serde_json-1.0.149` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R274 | `leb128fmt-0.1.0` | Both | A | `wasm-encoder-0.244.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R275 | `libc-0.2.184` | Both | A | `errno-0.3.14` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R276 | `libc-0.2.189` | Both | L | `dlmalloc-0.2.14` cfgn | ? | Kit, ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R277 | `linked-hash-map-0.5.6` | Both | A | `yaml-rust-0.4.5` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R278 | `linux-raw-sys-0.12.1` | Both | A | `rustix-1.1.4` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R279 | `log-0.4.29` | Both | A | `env_filter-1.0.1` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R280 | `memchr-2.8.0` | Both | A | `aho-corasick-1.1.4` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R281 | `moto-rt-0.17.4` | Both | L | `std-0.0.0` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R282 | `once_cell-1.21.4` | Both | A | `tempfile-3.27.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R283 | `once_cell_polyfill-1.70.2` | Both | A | `anstyle-wincon-3.0.11` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R284 | `ppv-lite86-0.2.21` | Both | A | `rand_chacha-0.9.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R285 | `pretty_env_logger-0.5.0` | Both | A | `intrinsic-test-0.1.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R286 | `prettyplease-0.2.37` | Both | A | `wit-bindgen-rust-0.51.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R287 | `proc-macro2-1.0.106` | Both | A | `assert-instr-macro-0.1.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R290 | `quickcheck-1.1.0` | Both | A | `stdarch_examples-0.0.0` d | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R291 | `quote-1.0.45` | Both | A | `assert-instr-macro-0.1.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R292 | `r-efi-5.3.0` | Both | L+A | `r-efi-alloc-2.1.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R293 | `r-efi-6.0.0` | Both | A | `getrandom-0.4.2` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R294 | `r-efi-alloc-2.1.0` | Both | L | `std-0.0.0` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R295 | `rand-0.10.1` | Both | A | `quickcheck-1.1.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R296 | `rand-0.9.4` | Both | A | `stdarch-gen-loongarch-0.1.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R297 | `rand-0.9.5` | Both | L | `alloctests-0.0.0` d | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R298 | `rand_chacha-0.9.0` | Both | A | `rand-0.9.4` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R299 | `rand_core-0.10.0` | Both | A | `getrandom-0.4.2` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R300 | `rand_core-0.9.5` | Both | L+A | `rand-0.9.5` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R301 | `rand_xorshift-0.4.0` | Both | L | `alloctests-0.0.0` d | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R302 | `rayon-1.11.0` | Both | A | `intrinsic-test-0.1.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R303 | `rayon-core-1.13.0` | Both | A | `rayon-1.11.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R304 | `regex-1.12.3` | Both | A | `env_filter-1.0.1` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R305 | `regex-automata-0.4.14` | Both | A | `regex-1.12.3` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R306 | `regex-syntax-0.8.10` | Both | A | `regex-1.12.3` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R307 | `rustc-demangle-0.1.28` | Both | L+A | `std-0.0.0` n | ? | Kit, ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R308 | `rustc-literal-escaper-0.0.8` | Both | L | `proc_macro-0.0.0` n | ? | Kit, ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R309 | `rustix-1.1.4` | Both | A | `tempfile-3.27.0` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R310 | `ryu-1.0.23` | Both | A | `serde_yaml-0.8.26` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R311 | `same-file-1.0.6` | Both | A | `walkdir-2.5.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R312 | `semver-1.0.28` | Both | A | `wasmparser-0.235.0` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R313 | `serde-1.0.228` | Both | A | `indexmap-2.13.1` cfgn?/d | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R314 | `serde_core-1.0.228` | Both | A | `bstr-1.13.1` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R315 | `serde_derive-1.0.228` | Both | A | `serde-1.0.228` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R316 | `serde_json-1.0.149` | Both | A | `intrinsic-test-0.1.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R317 | `serde_with-3.18.0` | Both | A | `stdarch-gen-arm-0.1.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R318 | `serde_with_macros-3.18.0` | Both | A | `serde_with-3.18.0` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R319 | `serde_yaml-0.8.26` | Both | A | `stdarch-gen-arm-0.1.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R320 | `shlex-1.3.0` | Both | A | `cc-1.2.59` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R321 | `shlex-2.0.1` | Both | L | `cc-1.4.3` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R324 | `syn-2.0.117` | Both | A | `assert-instr-macro-0.1.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R326 | `tempfile-3.27.0` | Both | A | `stdarch-gen-common-0.1.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R327 | `termcolor-1.4.1` | Both | A | `env_logger-0.10.2` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R328 | `unicode-ident-1.0.24` | Both | A | `proc-macro2-1.0.106` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R329 | `unicode-xid-0.2.6` | Both | A | `wit-parser-0.244.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R330 | `unwinding-0.2.10` | Both | L | `unwind-0.0.0` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R331 | `utf8parse-0.2.2` | Both | A | `anstream-1.0.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R333 | `walkdir-2.5.0` | Both | A | `stdarch-gen-arm-0.1.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R334 | `wasip1-1.0.0` | Both | L | `std-0.0.0` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R335 | `wasip2-1.0.2+wasi-0.2.9` | Both | A | `getrandom-0.3.4` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R336 | `wasip2-2.0.1+wasi-0.2.12` | Both | L | `std-0.0.0` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R337 | `wasip3-0.4.0+wasi-0.3.0-rc-2026-01-06` | Both | A | `getrandom-0.4.2` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R338 | `wasip3-0.9.0+wasi-0.3.0` | Both | L | `std-0.0.0` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R339 | `wasm-encoder-0.244.0` | Both | A | `wasm-metadata-0.244.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R340 | `wasm-metadata-0.244.0` | Both | A | `wit-bindgen-rust-0.51.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R341 | `wasmparser-0.235.0` | Both | A | `wasmprinter-0.235.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R342 | `wasmparser-0.244.0` | Both | A | `wasm-encoder-0.244.0` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R343 | `wasmprinter-0.235.0` | Both | A | `stdarch-test-0.1.0` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R344 | `winapi-util-0.1.11` | Both | A | `same-file-1.0.6` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R345 | `windows-link-0.2.1` | Both | A | `windows-sys-0.61.2` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R346 | `windows-sys-0.61.2` | Both | A | `anstyle-query-1.1.5` cfgn | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R347 | `wit-bindgen-0.51.0` | Both | A | `wasip2-1.0.2+wasi-0.2.9` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R348 | `wit-bindgen-0.62.0` | Both | L | `wasip2-2.0.1+wasi-0.2.12` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R349 | `wit-bindgen-core-0.51.0` | Both | A | `wit-bindgen-rust-0.51.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R350 | `wit-bindgen-rust-0.51.0` | Both | A | `wit-bindgen-rust-macro-0.51.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R351 | `wit-bindgen-rust-macro-0.51.0` | Both | A | `wit-bindgen-0.51.0` n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R352 | `wit-component-0.244.0` | Both | A | `wit-bindgen-rust-0.51.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R353 | `wit-parser-0.244.0` | Both | A | `wit-bindgen-core-0.51.0` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R354 | `yaml-rust-0.4.5` | Both | A | `serde_yaml-0.8.26` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R355 | `zerocopy-0.8.48` | Both | A | `ppv-lite86-0.2.21` n | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |
| R356 | `zerocopy-derive-0.8.48` | Both | A | `zerocopy-0.8.48` cfgn/d/n? | ? | ? | ? | ? | PARTIAL | Uncertain | ST | A/S |

## 6. Verification boundary

Validation found 215 unique evidence rows (14 VERIFIED, 194 PARTIAL, 7 MISSING), including one for every targeted record. All 639 original component records matched the corresponding fields in the existing assessment report, which still reads BLOCKED. The acquisition checks cover the signed producer subjects, wheel ELF equality, archive comparisons, Git object identities, OCI descriptor relationships and record-level accounting above. The earlier application test and hosted CI results remain historical. This phase did not run an application build, change a gate, replace dependencies, relink a production library or publish material. No legal clearance is asserted. Refer unresolved licensing choices, modification notices and recipient replacement obligations to a qualified open-source licensing professional before distribution.
