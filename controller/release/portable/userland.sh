#!/bin/bash
# Compare against the installed tree using the existing local RV32 toolchain,
# musl, ncurses and TLS libraries. Build in a fresh temporary directory.
set -eu
umask 077
cd "$(dirname "$0")/../../.."
source userland/env.sh
stage=$(cd "$1" && pwd -P)
dest=$(mktemp -d "$root/.work/verify-tools.XXXXXX")
trap 'rm -rf "$dest"' EXIT
cd "$dest"
unzip -q "$stage/guest-source-review.zip" upstream/busybox-1.37.0.tar.bz2 upstream/nano-8.4.tar.xz configs/busybox.config configs/busybox.time recipes/userland/tls/'*'
tar xf upstream/busybox-1.37.0.tar.bz2
tar xf upstream/nano-8.4.tar.xz
compare() {
    "$STRIP" -s "$1" -o "$dest/verify"
    cmp "$dest/verify" "$root/.work/distro59/tree/$2"
    echo "MATCH $2"
}
cd busybox-1.37.0
cp ../configs/busybox.config .config
yes '' | make oldconfig > ../config.log
# Reproduce the original local timestamp embedded in the BusyBox banner.
stamp=$(cat ../configs/busybox.time)
sed -i '' "s/^#define AUTOCONF_TIMESTAMP .*/$stamp/" include/autoconf.h
make -j2 ARCH=riscv CROSS_COMPILE="$cross" CC="$CC" HOSTCC=cc busybox > ../build.log 2>&1 || { tail -20 ../build.log; exit 1; }
compare busybox bin/busybox
cd ../nano-8.4
export PKG_CONFIG=false
target="--build=$(sh config.guess) --host=riscv32-linux-musl"
gl_cv_func_strcasecmp_works=yes CPPFLAGS="-I$sys/include/ncurses" CFLAGS=-Os ./configure -C $target --enable-tiny --disable-nls --disable-utf8 --disable-libmagic > ../config.log 2>&1 || { tail -15 ../config.log; exit 1; }
make -j2 > ../build.log 2>&1 || { tail -20 ../build.log; exit 1; }
compare src/nano bin/nano
cd "$dest"
tls="$root/.work/bridge50/tls"
src=${IDF_PATH:-$HOME/.espressif/v6.0.2/esp-idf}/components/mbedtls/mbedtls
"$CC" -DTF_PSA_CRYPTO_USER_CONFIG_FILE='"fast50.h"' -Wall -Werror -DIDLE_SECONDS=30 -s -DMBEDTLS_USER_CONFIG_FILE='"config.h"' -Irecipes/userland/tls -I"$src/include" -I"$src/tf-psa-crypto/include" -I"$src/tf-psa-crypto/drivers/builtin/include" recipes/userland/tls/https50.c -Wl,--start-group "$tls"/library/*.a $(find "$tls"/tf-psa-crypto -name '*.a') -Wl,--end-group -o fast50
cmp fast50 "$root/.work/distro59/tree/usr/tlnet47/fast50"
echo "MATCH usr/tlnet47/fast50"
