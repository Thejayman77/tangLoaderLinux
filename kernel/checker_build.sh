#!/bin/bash
set -eu
source userland/env.sh
cd .work/rw38
test -f src.tar.xz || curl -fLsS https://mirrors.edge.kernel.org/pub/linux/kernel/people/tytso/e2fsprogs/v1.47.2/e2fsprogs-1.47.2.tar.xz -o src.tar.xz
echo '08242e64ca0e8194d9c1caad49762b19209a06318199b63ce74ae4ef2d74e63c  src.tar.xz' | shasum -a 256 -c -
test -d e2fsprogs-1.47.2 || tar xf src.tar.xz
cd e2fsprogs-1.47.2
export PKG_CONFIG=false CFLAGS="-Os -D_FILE_OFFSET_BITS=64" LDFLAGS="-static"
# musl exposes lseek64 as a macro. The link-only Autoconf probe misses it.
# Check both the alias and 64-bit off_t before caching the result. This
# survives config.h regeneration during make.
printf '%s\n' '#define _LARGEFILE64_SOURCE' '#include <unistd.h>' '#ifndef lseek64' '#error expected musl alias' '#endif' \
    '_Static_assert(sizeof(off_t)==8, "need wide offsets");' \
    'int main(void){return lseek64(0,0,SEEK_CUR)<0;}' | "$CC" -x c - -x none -o ../seek-check
test -f config.status || ac_cv_func_lseek64=yes ./configure --build=$(sh config/config.guess) --host=riscv32-linux-musl --disable-nls --disable-elf-shlibs --disable-uuidd --disable-fuse2fs --disable-libmount --disable-blkid-debug --disable-tls --disable-backtrace --disable-defrag --disable-imager --disable-resizer --disable-debugfs --disable-e2initrd-helper --disable-mmp
# musl aliases lseek64 to native lseek with 64-bit off_t.
grep -q '^#define SIZEOF_OFF_T 8' lib/config.h
grep -q '^#define HAVE_LSEEK64 1' lib/config.h
grep -q '^#define HAVE_LSEEK64_PROTOTYPE 1' lib/config.h
make -j2 libs
sed -i '' 's/-rdynamic//g' e2fsck/Makefile
make -C e2fsck -j2 e2fsck
"$STRIP" -s e2fsck/e2fsck -o ../e2fsck
