#!/bin/sh
set -eu
sed '/^make -j3 KCONFIG/,$d' /kernel/build-guest.sh >/start
. /start
sed 's/CONFIG_EXT2_FS=y/CONFIG_EXT4_FS=y/' /kernel/rv32.config >/cfg
echo 'CONFIG_RISCV_EMULATED_UNALIGNED_ACCESS=y' >> /cfg
cat >>/cfg <<EOF
CONFIG_NET=y
CONFIG_INET=y
CONFIG_NETDEVICES=y
CONFIG_NET_CORE=y
CONFIG_NET_VENDOR_LITEX=n
CONFIG_ETHERNET=y
CONFIG_VIRTIO_NET=y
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

CONFIG_PACKET=n
CONFIG_UNIX=n
CONFIG_IPV6=n
CONFIG_NETFILTER=n
EOF
cp /kernel/net/tlnet.c block/
sed -i '/^static int tlcard_probe/i #include "tlnet.c"' block/tlcard.c
sed -i '/ra_pages = 2;/a\        if (writable && !of_property_read_bool(pdev->dev.of_node, "tangloader,maintenance")) tl_register_net();' block/tlcard.c
make -j2 KCONFIG_ALLCONFIG=/cfg allnoconfig
make -j2 Image >/compile.log 2>&1 || { tail -25 /compile.log; exit 1; }
tar cf /dev/vda arch/riscv/boot/Image .config System.map block/tlcard.c /compile.log
sync
echo BUILD_OK
