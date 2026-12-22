# Source retrieval and library replacement

**Binary redistribution is BLOCKED for both Linux x86-64 images.** This guide
covers the local and demo builds inspected for AP-08. It includes source
references and a whole-library replacement test. It makes no source offer.
Reconcile the actual release image digests and all inherited layers with the
inventory before distribution.

## Obtaining the inputs

Use [source-map.json](source-map.json) with the three notice files. The
dashboard notice file is `NODE-NOTICES.txt` in the archive and
`frontend/public/third-party-notices.txt` in the repository. The following
example retrieves BusyBox in a new directory on Linux with Python 3 and curl.
Repeat for each recipe, keeping different revisions in separate directories.

```python
import hashlib
import json
import subprocess
from pathlib import Path
from urllib.parse import urljoin

record = json.loads(Path("source-map.json").read_text())["aports"]["runtime/busybox"]
folder = Path("busybox-current")
folder.mkdir()
inputs = {"APKBUILD": {"url": record["recipe"], "sha256": record["sha256"]}}
inputs.update(record["inputs"])
for name, item in inputs.items():
    if Path(name).name != name or name in ("", ".", ".."):
        raise ValueError(name)
    url = item.get("url", urljoin(record["recipe"], name))
    output = folder / name
    subprocess.run(
        ["curl", "--proto", "=https", "--proto-redir", "=https", "-fsSL", url, "-o", str(output)],
        check=True,
    )
    algorithm = "sha512" if "sha512" in item else "sha256"
    if hashlib.new(algorithm, output.read_bytes()).hexdigest() != item[algorithm]:
        raise ValueError(f"Checksum mismatch for {name}")
```

For `aports`, use the **input key as the local filename**. An omitted URL
means that file sits beside `APKBUILD` at the exact commit in `recipe`.
Some external URLs have different basenames. Reject any digest mismatch.
The audit checked 32 recipe files by SHA-256 and found matching bytes for
all 275 distinct SHA-512 values in their 355 input records. The latter
checksums come from the recipes. In `sharp_libvips` and `other_sources`,
download `url` and verify the indicated hash. The sharp-libvips hashes
record bytes retrieved during this audit. They do not authenticate the
upstream build or prove that the shipped binary used these precise bytes.

## Alpine, certificates and compiler runtimes

1. In [alpine-inventory.json](alpine-inventory.json), match each APK to its
   origin `o` and commit `c`. Collect `runtime` for the final filesystem and
   `superseded` for earlier BusyBox, krb5 and SQLite packages in image layers.
   Keep the **entire** package directory at each [aports](https://gitlab.alpinelinux.org/alpine/aports)
   commit, including any install scripts and triggers outside the checksums.
   Collect the upstream archives, build configuration and patches in the map.
2. In an isolated [Alpine build environment](https://wiki.alpinelinux.org/wiki/Creating_an_Alpine_package)
   for the correct release and architecture, stage the archives under
   `SRCDEST`. Keep in-tree inputs beside the recipe. Run `abuild verify`
   and `abuild -r` as the builder, saving the tool versions, package index,
   patches and installation scripts. Compare installed files to each layer.
   For a modified shared library, install the rebuilt package in a disposable
   derived image, preserving ABI, SONAME and symlinks. Verify the process
   loaded it and exercise the affected application path.
3. Retain the [Alpine CA sources](https://distfiles.alpinelinux.org/distfiles/v3.25/ca-certificates-20261020.tar.bz2)
   and the bundle generation recipe. Separately retain the certifi 2024.8.30
   archive and pip 25.0.1 vendoring changes for CPython's ensurepip wheel.
   Compare the covered data to both delivered copies and make the corresponding
   source and any changes available with clear recipient instructions under
   [MPL 2.0 section 3](https://www.mozilla.org/en-US/MPL/2.0/#responsibilities).
4. Use `runtime/gcc` for Alpine's GCC 15.2.0-r9 and `greenlet/gcc` for the two
   Greenlet libraries from Alpine 3.22, GCC 14.2.0-r6. Pydantic Core 2.50.5
   includes a different libgcc from [GCC 12.4.0](https://gcc.gnu.org/pub/gcc/releases/gcc-12.4.0/).
   Match [native-verified.json](native-verified.json) and
   [cross-match.json](cross-match.json) to the Linux amd64 toolchain
   `ghcr.io/rust-cross/rust-musl-cross@sha256:fb7229c2a7dd84957e3a46f8bec7d01c4ec7c295ad159606623093a0a9286253`.
   Preserve the [CI configuration](https://github.com/pydantic/pydantic/blob/v2.14.4/.github/workflows/ci.yml)
   and [musl build action](https://github.com/PyO3/maturin-action/blob/e83996d129638aa358a18fbd1dfb82f0b0fb5d3b/src/index.ts).
   The matched executable sections leave differences in ELF metadata. Obtain
   exact toolchain patches, flags and wheel repair steps. Check the
   [GCC exception](https://spdx.org/licenses/GCC-exception-3.1.html)
   separately for each use, including redistribution of the runtime itself.

The 143 entries in `other_sources` cover GCC 12.4.0, Node.js, CPython,
20 Python source distributions, 19 ensurepip-related archives and 101 crates
from Pydantic Core's Cargo.lock. Check these against `uv.lock`, the Python
notices and the embedded Cargo.lock. Use `frontend/package-lock.json`
and the dashboard notices for npm integrity values, bundled code and fonts.
Retain the [CPython](https://www.python.org/ftp/python/3.12.16/Python-3.12.16.tar.xz)
and [Node.js](https://nodejs.org/dist/v24.24.0/node-v24.24.0.tar.xz)
sources with the official image build recipes corresponding to the pinned
base digests. Recheck vendored files separately from package versions.

## Rebuilding the sharp library

The [sharp 0.35.6](https://github.com/lovell/sharp/tree/v0.35.6) bridge
loads `@img/sharp-libvips-linuxmusl-x64` 1.3.5. Its shared object contains
static components, including libvips itself. Passing the replacement test
below establishes only that the shared object can be changed.

1. Obtain [the build tree](https://github.com/lovell/sharp-libvips/tree/2f980c03e4bdb18da89c4761bfd9828d6b4dd158)
   at the revision in `sharp_libvips.sharp-libvips`. The map includes the
   build archive, 28 source archives and four downloaded patches. The
   `line` fields refer to `build/posix.sh`. Keep the patches to GLib,
   mozjpeg, libultrahdr and libvips, plus every inline edit and generated
   linker script. Keep `versions.properties`, `build.sh`, the platform
   Dockerfile and toolchain files. The archive's two build scripts and
   versions file were checked against the pinned build records.
2. Work in an isolated Linux amd64 checkout in a path without spaces.
   The upstream command is `bash build.sh linuxmusl-x64`. First capture
   the exact Alpine 3.20 builder digest, package versions, Rust toolchain,
   Cargo inputs after librsvg's workspace update, subprojects and notices.
   Replace moving downloads with authenticated local inputs. Save the
   original commit timestamp for `SOURCE_DATE_EPOCH`. A fresh network
   build alone cannot establish equivalence.
3. Before `# Cleanup` in `build/posix.sh`, save `$DEPS` and `$TARGET`
   including object files, unstripped libraries, static archives, headers,
   pkg-config data, `vips.map` and the output of `ninja -C _build -t commands`
   in the vips directory. Preserve compiler and linker flags, Meson settings
   and the scripts to install the result. Exclude credentials and private
   build metadata. Rebuild a modified covered component, reinstall its
   archive and rerun the dependent builds and final C++ link from clean
   build directories. Preserve the SONAME and ABI. Extract the resulting
   `lib/libvips-cpp.so.8.18.8` from `sharp-libvips-linuxmusl-x64.tar.gz`.
4. Give recipients the applicable source and usable relinking materials
   with modification notices. Preserve the rights to modify covered
   libraries and reverse engineer to debug changes under the relevant
   [LGPL 2.1](https://spdx.org/licenses/LGPL-2.1-only.html) and
   [LGPL 3](https://spdx.org/licenses/LGPL-3.0-only.html) terms.

## Verifying whole-library replacement

Set `IMAGE` to a locally available inspected image. Run from this directory
once for each target. Place the trusted compatible library in `replacement/`
as a regular file named `libvips-cpp.so.8.18.8`. For a control run, use
`docker create` and `docker cp` to copy it from
`/srv/web/node_modules/@img/sharp-libvips-linuxmusl-x64/lib/` in the same
image, then remove that disposable container.

```sh
docker run --rm --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges --entrypoint node \
  -e LD_LIBRARY_PATH=/replacement \
  --mount "type=bind,src=$PWD/relink.mjs,dst=/relink.mjs,readonly" \
  --mount "type=bind,src=$PWD/replacement,dst=/replacement,readonly" \
  "$IMAGE" /relink.mjs
```

[relink.mjs](relink.mjs) checks the actual mapped path and round-trips one
RGB pixel through PNG. Both AP-08 targets passed with an external copy of
their own library. Both rejected fallback to the internal copy when the
replacement mount and search path were omitted.

**Still required before conveying binaries** — Collect and verify missing
build and installation inputs, document toolchain and wheel changes, test a
modified static component through the full relink, and confirm usable
recipient access to corresponding source, notices and relinking materials
for each exact image. Retain the original licenses and check the delivery
method against each applicable license, including [GPL 2 section 3](https://spdx.org/licenses/GPL-2.0-only.html).
