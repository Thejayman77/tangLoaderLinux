#!/bin/sh
# Only for kernel/vm.sh's ephemeral Alpine guest.
set -eu
test -f /kernel/tlcard.c
test "$(cat /sys/block/vda/size)" = 65536
test "$(cat /sys/block/vda/ro)" = 0
test "$(cat /sys/block/vdb/ro)" = 1
test "$(cat /sys/block/vdc/size)" = 288881
test "$(cat /sys/block/vdc/ro)" = 1
cd /
apk add build-base clang19 llvm19 lld flex bison perl bc openssl-dev xz python3 e2fsprogs
head -c 147906904 /dev/vdc | tar xJf -
cd /linux-6.12
export ARCH=riscv LLVM=1
cat /.work/linux-on-litex-vexriscv/buildroot/patches/linux/6.12/0021*.patch | patch -p1
cp /kernel/tlcard.c block/
cat >>block/bdev.c <<'EOF'

bool tl_writer_accounting(void);
bool tl_writer_accounting(void)
{
	return !bdev_allow_write_mounted;
}
EOF
echo 'obj-y += tlcard.o' >>block/Makefile
make -j3 KCONFIG_ALLCONFIG=/kernel/rv32.config allnoconfig
make -j3 Image >/rebuild.log 2>&1 || { tail -50 /rebuild.log; exit 1; }
mkdir /seed
echo TL-CARD-OK >/seed/proof
python3 -c 'open("/seed/blob","wb").write(bytes(range(256))*128)'
truncate -s 1M /test.ext2
mke2fs -q -F -b 1024 -t ext2 -m 0 -d /seed /test.ext2
tar cf /dev/vda arch/riscv/boot/Image .config System.map block/tlcard.c /test.ext2 /rebuild.log
sync
