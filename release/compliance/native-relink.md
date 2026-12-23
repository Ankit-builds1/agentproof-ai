# Native source review and partial relink

**Both Linux x86-64 images remain blocked for binary distribution.** The test
below changes a real library and links a small, separate diagnostic caller.
Neither copy of sharp was relinked. Do not distribute the diagnostic binaries
as product relinking materials.

## What the images show

The two local image IDs in the original review carry the same
`libvips-cpp.so.8.18.8` bytes, SHA-256
`1ab2bcc62a89a65eafc43b0aeb41a59719f57a238d2f904c1d102e708c0fe57a`.
In both images, `require("sharp").versions` from `/srv/web` reported
sharp 0.35.6 and vips 8.18.8. It supplied no individual dependency versions.
The ELF file contains feature strings for libexif, pangocairo, libheif
(dynamic module false), librsvg and libuhdr. It also contains
`../glib/gdatetime.c`, `mozjpeg version 5.0.0 (build 20261128)` and
`nsgif_create`. These support inclusion without proving exact upstream
revisions. The musl recipe builds proxy-libintl and FriBidi. Searching for
their names did not establish which objects survived the linker.

## Source terms and unresolved questions

[Native source notices](relocation/native-inputs.json) contains 41 texts
from the packaging tree and all 28 component archives. Use the archive
keys and SHA-256 values with [the source map](source-map.json) under
`sharp_libvips`. For each entry, encode `text` with `encoding`, verify its
SHA-256 and compare it to the exact member named by `path`. Keep the
upstream notices, headers, source modifications and patch credits.
These selected grants supplement the packaged browser notices. They
do not cover every nested input or settle which terms govern the final
linked objects.

| Source evidence | Remaining decision |
| --- | --- |
| Cairo 1.18.6 COPYING offers LGPL 2.1 or MPL 1.1 for the implementation. The package records MPL 1.1. | Reconcile the selected terms with source changes and any third-party exceptions. |
| GLib 2.91.0 COPYING points to LGPL-2.1-or-later. A separate LGPL-2.1-only text is present. | Identify the grants of the exact linked files before relying on the packaged LGPLv3 notice. The presence of a license text alone does not establish inclusion. |
| libexif 0.6.26 `libexif/exif-byte-order.c`, Pango 1.58.2 `pango/pango-layout.c`, proxy-libintl 0.5 `libintl.c` and libvips 8.18.8 `libvips/iofuncs/init.c` allow version 2 or later. | Confirm the choice for every linked object. libexif and libvips ship a 2.1 text, while Pango and proxy-libintl ship the GNU Library version 2 text. Preserve the original headers. |
| FriBidi 1.0.18 `lib/fribidi.c` and librsvg 2.63.4 workspace manifest specify LGPL 2.1 or later. libheif 1.23.7 `libheif/api/libheif/heif.cc` specifies LGPL 3 or later. | Reconcile upstream wrapper, application, Rust crate and library terms separately with the final link. |
| libultrahdr 2.0.2 LICENSE says both MIT and Apache 2.0. The packaged summary names MIT. Highway 1.4.0 offers BSD 3-Clause or Apache 2.0 for most files with exceptions. FreeType 2.15.0 has two license paths. | Keep both libultrahdr texts. Confirm the scope of the package's BSD and FreeType choices, exceptions and required credits. |
| mozjpeg archive root pins `08265790774cd0714832c9e675522acbe5581437`. Its LICENSE.md describes IJG, zlib and BSD scopes. libvips includes `libvips/foreign/libnsgif/COPYING` with MIT terms. | Preserve the IJG acknowledgment and modification record, check the enabled JPEG objects and identify the exact libnsgif revision and local patches. |

Have a qualified open-source licensing professional review unresolved
license choices, source delivery, modifications and applicable replacement
or relinking requirements before distribution.

## Reproduce the static-library diagnostic

Use a new local directory. Copy [probe.sh](relocation/probe.sh) there.
Retrieve `sharp_libvips.exif` as `source.tar.xz` using the URL and SHA-256
in the source map. The script verifies the archive again before unpacking.
Use a trusted Linux amd64 Docker host. Run only reviewed code and use a
disposable builder with no secrets. The source remains read-only. Only
the initial builder setup needs a network connection.

```sh
set -eu
docker build -t agentproof-link:probe - <<'EOF'
FROM alpine:3.20@sha256:d9e853e87e55526f6b2917df91a2115c36dd7c696a35be12163d44e6e2a4b6bc
RUN apk --no-cache add build-base binutils xz
USER 65534:65534
EOF
id=$(docker create --network none --cpus=2 --memory=512m --pids-limit=96 \
  --cap-drop ALL --security-opt no-new-privileges \
  --mount "type=bind,src=$PWD/source.tar.xz,dst=/source.tar.xz,readonly" \
  --mount "type=bind,src=$PWD/probe.sh,dst=/probe.sh,readonly" \
  agentproof-link:probe sh -c 'tr -d "\r" </probe.sh >/tmp/diagnose.sh && sh /tmp/diagnose.sh')
trap 'docker rm "$id" >/dev/null' EXIT
docker start -a "$id"
test "$(docker inspect -f '{{.State.ExitCode}}' "$id")" = 0
docker cp "$id:/tmp/proof" .
for image in ap08verify-agentproof ap08demo:verify
do
  docker run --rm -i --network none --read-only --cap-drop ALL \
    --security-opt no-new-privileges --entrypoint python \
    --mount "type=bind,src=$PWD/proof,dst=/proof,readonly" "$image" - <<'PY'
import ctypes

for stage, label in [("original", b"Intel"), ("modified", b"Intel-relinked")]:
    lib = ctypes.CDLL("/proof/" + stage + ".so")
    lib.probe_name.restype = ctypes.c_char_p
    result = lib.probe_name()
    assert result == label
    print(result)
PY
done
```

The 22 December 2026 local test used Alpine 3.20.10 with build-base
0.5-r3, GCC and G++ 13.2.1_git20240309-r1, binutils 2.42-r1, GNU make
4.4.1-r2 and xz 5.8.3-r0. The builder package repository can change.
With networking disabled, the script rebuilt libexif from source,
changed the byte-order label and linked the same caller object against
both archives. Both images returned `Intel` and then `Intel-relinked`.
Neither shared object required a dynamic libexif dependency. Local
`proof/` contains the patch, build logs, settings, archives and objects.

| Diagnostic file | SHA-256 observed locally |
| --- | --- |
| caller.o | `89addabc8aa58aac874e50e8970c4f0b89f860a137ebf44828d60cfe2bc3db73` |
| original.a | `ff064d57a67e18396e8fe0b2b3668ffcf289272d63fa4f64f68832710e4a4711` |
| modified.a | `6e4ef24b54aa1a7e28186685b28b2e27fb9f7fd0fc8aa39617225f3f04f7b28d` |
| original.so | `0b25550fc94ec9b563dfd96b979ff6e5c14ae14814ff70f6b60cfcbcd92ec2e9` |
| modified.so | `d7fc35a8853dcee6678660195df961d3bf84b7d08a474413f45701cabac9a9e3` |

## Remaining production work

Follow [the full build procedure](SOURCES.md#rebuilding-the-sharp-library).
The upstream builder uses a moving Alpine tag, unpinned nightly Rust,
cargo-c and Meson, and `cargo update --workspace`. Obtain the original
builder identity, resolved Rust sources, final link map and complete
matching build and installation inputs. Preserve static objects before
cleanup. Repeat the modification in that build, link the complete
libvips C++ library, load it through sharp and exercise the changed
feature. Recheck the final recipient package on a clean machine.
