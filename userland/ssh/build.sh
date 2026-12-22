#!/bin/bash
set -eo pipefail
cd "$(dirname "$0")/../.."
source userland/env.sh
set -u
version=dropbear-2026.95
sha=931b8ed5e8f5493951af656bf0e52164e7cc49a073f8942fabb580472680ad36
mkdir -p .work/ssh
cd .work/ssh
if ! test -f db.tar.bz2; then
    curl -fsSL "https://matt.ucc.asn.au/dropbear/releases/$version.tar.bz2" -o db.tar.bz2.part
    mv db.tar.bz2.part db.tar.bz2
fi
echo "$sha  db.tar.bz2" | shasum -a 256 -c -
test -d "$version" || tar xjf db.tar.bz2
cd "$version"
if ! cmp -s "$root/userland/ssh/localoptions.h" localoptions.h; then
    cp "$root/userland/ssh/localoptions.h" localoptions.h
    if test -f Makefile; then make clean >../clean.log 2>&1; fi
fi
if ! test -f Makefile || test "$root/userland/ssh/build.sh" -nt Makefile; then
    export CFLAGS='-Os -ffunction-sections -fdata-sections -fstack-protector-strong'
    export LDFLAGS='-Wl,--gc-sections'
    ./configure --host=riscv32-linux-musl --build="$(src/config.guess)" --enable-static \
      --disable-zlib --disable-shadow --disable-syslog --disable-lastlog --disable-utmp \
      --disable-wtmp --disable-utmpx --disable-wtmpx --enable-bundled-libtom \
      LTM_CFLAGS=-Os >../configure.log 2>&1 || { tail -20 ../configure.log; exit 1; }
fi
make -j5 PROGRAMS='dbclient dropbearkey dropbear' MULTI=1 >../make.log 2>&1 || { tail -20 ../make.log; exit 1; }
"$STRIP" -o ../dropbearmulti dropbearmulti
cp LICENSE ../LICENSE.dropbear
cd ..
file dropbearmulti
wc -c dropbearmulti
shasum -a 256 dropbearmulti
