# Publication compliance review for AgentProof AI 1.0.0

**Binary publication remains blocked for both Linux x86-64 images.** This is a technical review of the [original preparation commit](https://github.com/Ankit-builds1/agentproof-ai/commit/89bc7dd402dc8c45866b02d3be9728abf2332c93). It does not grant permission to publish. There is no public binary, recipient portal or source offer.

## Review scope

The two inspected Docker IDs were `6f51f9eb3bab3e1bee221bf353d1fcc24545fffccae62b8e14ed42daff3e57be` (Compose) and `d2db50de0c6c833414e3a9ab43fb7739a7ce12083d2bf362840c3b76fb9c24a5` (demo). Evidence applies to those builds. CI compares fresh package inventories and notice bytes. Identical versions do not prove identical executables. Recheck layers and binaries after any rebuild.

Each record number is its **one-based position** in [components.json](components.json). All 639 rows and all 316 review flags remain unchanged. Read the original terms, copyright ranges, source and role alongside [runtime](runtime-evidence.json), [Rust](rust-evidence.json) and [web](web-evidence.json) findings. The generated `compliance.json` joins them by number and includes the original unflagged records. See `compliance.md` for the individual actions, [the duty key](REDISTRIBUTION.md) for conditions and [the source guide](SOURCES.md) for build and delivery steps.

| Observation shared by both images | Records | Interpretation |
| --- | ---: | --- |
| Present | 109 | Includes an empty virtual package, executable feature evidence, packaged assets and inherited copies. Verify the exact upstream revision where only a parent version or code path is known. |
| Unknown | 198 | The evidence cannot establish inclusion or exclusion. Keep these grants and investigate further. |
| Build only | 6 | The identified tooling stays in build stages. Evaluate emitted helpers and derived code separately. |
| Absent from checked paths | 3 | CPython test modules and data under the pruned test directories. Preserve the upstream appendix. |

No status in this table clears a distribution obligation. A lock entry, source archive, compiler credit or residual string alone cannot establish file-level rights. Review alternatives with the upstream text. No blanket license election was made.

## Technical findings

- All 40 installed Alpine records and five superseded entries remain in the register. For flagged packages we compared package checksums and versions in APK databases in the two image exports. The empty virtual marker had no file payload. We inspected 32 pinned aports directories and added 19 recipe-side files, including triggers and pre/post-install scripts. [Additional Alpine grants](alpine-grants.json) preserve 14 source texts. The archive paths start with the source-map recipe key and input filename. Hashes apply to the original bytes after re-encoding the text.
- For each image we compared the 20 installed third-party Python distributions against the SHA-256-verified wheels selected from `uv.lock`. [Wheel results](wheel-comparison.json) record 991 byte matches under site-packages, excluding generated RECORD files. The greenlet header also exists at the relocated include path. Its wheel bytes match the copy under site-packages. Toolchain and repair changes before wheel publication remain open. Both Pydantic Core extensions match the locked wheel's ELF at SHA-256 `1fcb9a8aaeccbebeffef3ad244e1a6df0efa391a3ff2033f371090e087a6aaf4`.
- Both embedded ensurepip wheels matched CPython 3.12.16. The vendored six.py reports 1.16.0. The virtualenv helper matches the uv 0.11.12 source. The compiler lock contains five additional inputs beyond the Rust notice inventory. See [the supplement](RUST-SUPPLEMENT.txt) before reviewing selections. Of 196 flagged Rust rows, 23 had positive inclusion evidence. The other 173 need compiler features, object lists or equivalent evidence.
- Node matched the official Linux x64 musl runtime executable. The additional source map includes Docker recipes, the source of the generated helper, Rust inputs, npm tarballs and Next build metadata. The `@vercel/og` patch applied but two outputs differed from the Next compilation. Obtain the exact build transforms and establish whether any covered output reaches either image or the browser.
- [Native relinking](native-relink.md) documents the tested change to libexif, the unchanged caller object, build flags and both observed results. It also explains why that diagnostic cannot replace the production static link. Keep the 41 [native grant texts](relocation/native-inputs.json), including both libultrahdr terms. Review Highway and FreeType alternatives. Verify the GCC runtime exception separately from redistribution of the runtime libraries.

## Private source inputs and access

The original cache has 483 distinct hash-addressed payloads. The enlarged **partial** cache contains 728 distinct payloads for 821 logical references plus the two maps. Some archives serve multiple records. SHA-256 of `AgentProof-source-inputs-partial.tar` is `0b9433ac026754dc9066e4e946e6b343c5e55ad1197f81f42753605fbf98d59d`. It is local review material. It excludes the production linker inputs described below. Do not send it to recipients as a complete source bundle.

A reviewer with authorized access to the private tar can look up the logical name in `source-index.json`, then read the named `sha256/<digest>` or `sha512/<digest>` member. Verify the content digest and use the original filename required by the relevant build recipe. Never execute unreviewed sources or extract the entire tar into a working checkout.

Without the private cache, [source-map.json](source-map.json) supplies the exact recipe and source URLs. Resolve a missing input URL relative to its APKBUILD URL. [additional-sources.json](additional-sources.json) supplies the remaining HTTPS URLs and SHA-256 values. Use each entry's URL, verify the named digest and preserve directory structure. Entries under `candidates/` identify potential inputs, not proven source matches. Git blob IDs supplement the SHA-256 checks. The [retrieval example](SOURCES.md#obtaining-the-inputs) demonstrates the procedure. Neither map guarantees continued upstream availability.

To reproduce the expanded tar, stage the original verified tar and place additional payloads in `additions/sha256/<digest>`. Run from the repository root in a fresh local output directory with Python 3.12.

```python
from pathlib import Path

from release.sources import extend_cache

extend_cache(
    Path("partial-source-inputs.tar"),
    Path("additions"),
    Path("AgentProof-source-inputs-partial.tar"),
)
```

## Integrity checks and publication decision

Generate the two Trivy JSON files using the container workflow's scan options. Use local first and demo second. Keep scans private. From the repository root run

```sh
python -m release.closure local.json demo.json --cache AgentProof-source-inputs-partial.tar
python -m release.closure local.json demo.json --cache AgentProof-source-inputs-partial.tar --verify
python -m release.closure local.json demo.json --cache AgentProof-source-inputs-partial.tar --verify --publication
```

Output defaults to `.artifacts/closure`. The first command creates a review ZIP, checksum, source index and both reports. The second compares every ZIP entry and the checksum list to the reviewed inputs. CI omits the private cache and records that limitation. Its report and ZIP therefore differ from the locally verified package. The integrity checks can pass while publication is blocked. The third command must return **2** for this candidate. A malformed or incomplete review input fails validation separately. No command publishes anything.

## Decisions still required

1. Resolve unknown inclusions, alternate licenses and missing credits by obtaining the retained files and their modifications. Compare previous layers, generated browser assets and vendor patches. Record the applicable copyright and change disclosures. Preserve all currently supplied notices.
2. Obtain original toolchain images and versions, build settings, resolved Rust features, link maps, wheel repair commands, installation scripts, relevant object files and static archives. Resolve the difference in Next's generated files. Compare rebuilt payloads with the actual artifacts. Exercise an end-to-end modified library through sharp.
3. Ask a qualified open-source licensing professional to review the applicable [GPL](https://spdx.org/licenses/GPL-2.0-only.html), [LGPL](https://www.gnu.org/licenses/old-licenses/lgpl-2.1.en.html), [GCC exception](https://www.gnu.org/licenses/gcc-exception-3.1.html), [MPL 1.1](https://www.mozilla.org/en-US/MPL/1.1/) and [MPL 2.0](https://www.mozilla.org/en-US/MPL/2.0/) obligations, alternative grants and required recipient rights. The file comparisons are technical evidence only.
4. Establish an approved access method and a retention plan for every required delivery. Verify source retrieval, modification, installation and relinking from a clean recipient environment without private credentials. Provide actual recipient instructions and versioned checksums with the exact binaries only after clearance. No such route has been verified.
5. Submit the evidence and any change to the fail-closed publication gate for independent review. Obtain separate owner approval before each public action.
