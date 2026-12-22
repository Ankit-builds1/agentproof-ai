# SPDX-License-Identifier: Apache-2.0
# Local diagnostic only. Supply the hash-checked source at /source.tar.xz.
# This is a probe link, not the upstream sharp-libvips build.
set -eu
cd /tmp
echo '4a055ed6575e61ca46c3172be3c753cc16c9becd0f99ec71d58dd0e471476c0c  /source.tar.xz' | sha256sum -c -
tar -xJf /source.tar.xz
cd libexif-0.6.26
test "$(uname -m)" = x86_64
export CFLAGS='-march=nehalem -Os -fPIC -fno-asynchronous-unwind-tables -ffunction-sections -fdata-sections'
export LDFLAGS='-Wl,-z,pack-relative-relocs -Wl,--gc-sections'
export SOURCE_DATE_EPOCH=0
CPPFLAGS=-DNO_VERBOSE_TAG_DATA ./configure --prefix=/target --enable-static --disable-shared \
    --disable-dependency-tracking --disable-nls --disable-docs --without-libiconv-prefix \
    --without-libintl-prefix > /tmp/configure.log
mkdir /tmp/proof
cp config.log config.h /tmp/proof/
apk info -v | sort > /tmp/proof/builder-packages.txt
cd /tmp/libexif-0.6.26
cat > /tmp/proof/caller.cpp <<'CPP'
extern "C" {
#include <libexif/exif-byte-order.h>
const char *probe_name() { return exif_byte_order_get_name(EXIF_BYTE_ORDER_INTEL); }
}
CPP
c++ $CFLAGS -I. -c /tmp/proof/caller.cpp -o /tmp/proof/caller.o
for stage in original modified; do
    if [ "$stage" = modified ]; then
        file=libexif/exif-byte-order.c
        grep -qF 'SPDX-License-Identifier: LGPL-2.0-or-later' "$file"
        cp "$file" /tmp/original.c
        sed -i '1i /* Changed 2026-12-22 for AgentProof local relink test: change Intel label. */' "$file"
        sed -i 's/_("Intel")/_("Intel-relinked")/' "$file"
        diff -u /tmp/original.c "$file" > /tmp/proof/change.diff || test "$?" = 1
        make clean >/dev/null
    fi
    make -j2 V=1 > "/tmp/proof/$stage.log"
    cp libexif/.libs/libexif.a "/tmp/proof/$stage.a"
    c++ -shared $LDFLAGS -Wl,-Bsymbolic-functions -Wl,-z,defs -Wl,--exclude-libs=ALL \
        -Wl,-soname,probe.so /tmp/proof/caller.o "/tmp/proof/$stage.a" -o "/tmp/proof/$stage.so"
    readelf -d "/tmp/proof/$stage.so" > "/tmp/proof/$stage.dynamic"
    if grep -qF libexif "/tmp/proof/$stage.dynamic"; then exit 1; fi
done
cp COPYING /tmp/proof/
cd /tmp/proof
sha256sum caller.o *.a *.so
