#!/bin/sh
set -eu
# Inside the disposable build VM only. Reuse CP35's checked inputs.
sed '/^make -j3 KCONFIG/,$d' /kernel/build-guest.sh >/start
. /start
sed 's/CONFIG_EXT2_FS=y/CONFIG_EXT4_FS=y/' /kernel/rv32.config >/cfg
for mode in nano virt; do
 if test "$mode" = virt; then
 cat >>/cfg <<'CFG'
CONFIG_BLK_DEV=y
CONFIG_VIRTIO_MENU=y
CONFIG_VIRTIO_MMIO=y
CONFIG_VIRTIO_BLK=y
CONFIG_SERIAL_8250=y
CONFIG_SERIAL_8250_CONSOLE=y
CONFIG_SERIAL_OF_PLATFORM=y
CONFIG_POWER_RESET=y
CONFIG_POWER_RESET_SYSCON=y
CONFIG_POWER_RESET_SYSCON_POWEROFF=y
CONFIG_MFD_SYSCON=y
CONFIG_BLK_DEV_IO_TRACE=n
CONFIG_PROC_PID_IO_ACCOUNTING=y
CONFIG_TASK_IO_ACCOUNTING=y
CONFIG_TASK_XACCT=y
CONFIG_TASKSTATS=y
CFG
 fi
 make -j3 KCONFIG_ALLCONFIG=/cfg allnoconfig
 make -j3 Image >/$mode.log 2>&1 || { tail -30 /$mode.log; exit 1; }
 mkdir /$mode
 cp arch/riscv/boot/Image .config System.map /$mode/
 ls -l /$mode/Image
done
cd /
tar cf /dev/vda nano virt
sync
echo FINISHED
