#!/bin/sh
set -eu
sed '/^make -j3 KCONFIG/,$d' /kernel/build-guest.sh >/start
. /start
sed 's/CONFIG_EXT2_FS=y/CONFIG_EXT4_FS=y/' /kernel/rv32.config >/cfg
echo 'CONFIG_RISCV_EMULATED_UNALIGNED_ACCESS=y' >> /cfg
make -j2 KCONFIG_ALLCONFIG=/cfg allnoconfig
make -j2 Image >/compile.log 2>&1 || { tail -25 /compile.log; exit 1; }
tar cf /dev/vda arch/riscv/boot/Image .config System.map block/tlcard.c /compile.log
sync
echo BUILD_OK
