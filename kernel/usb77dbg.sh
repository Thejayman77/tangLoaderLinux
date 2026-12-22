#!/bin/sh
set -eu
sed '/^make -j3 KCONFIG/,$d' /kernel/build-guest.sh >/start
. /start
sed 's/CONFIG_EXT2_FS=y/CONFIG_EXT4_FS=y/' /kernel/rv32.config >/cfg
echo 'CONFIG_RISCV_EMULATED_UNALIGNED_ACCESS=y' >> /cfg
cat >>/cfg <<EOF
CONFIG_KALLSYMS=y
CONFIG_PRINTK_TIME=y
CONFIG_DETECT_HUNG_TASK=y
CONFIG_DEFAULT_HUNG_TASK_TIMEOUT=10
CONFIG_DEBUG_KERNEL=y
CONFIG_HIGH_RES_TIMERS=y
CONFIG_CRC32=y
CONFIG_FAT_FS=y
CONFIG_VFAT_FS=y
CONFIG_NLS=y
CONFIG_NLS_CODEPAGE_437=y
CONFIG_NLS_ISO8859_1=y
CONFIG_NLS_UTF8=y
CONFIG_NET=y
CONFIG_INET=y
CONFIG_NETDEVICES=y
CONFIG_NET_CORE=y
CONFIG_NET_VENDOR_LITEX=n
CONFIG_ETHERNET=n
CONFIG_PACKET=n
CONFIG_UNIX=n
CONFIG_IPV6=n
CONFIG_NETFILTER=n
EOF
cp /kernel/net/tl51.c block/tlnet.c
cp /kernel/net/tlusb.c block/
python3 /kernel/usb77.py
sed -i "1i #define TLUSB_DEBUG 1" block/tlusb.c
sed -i '/^static int tlcard_probe/i #include "tlnet.c"' block/tlcard.c
sed -i '/ra_pages = 2;/a\        if (writable && !of_property_read_bool(pdev->dev.of_node, "tangloader,maintenance")) tl_register_net();' block/tlcard.c
make -j2 KCONFIG_ALLCONFIG=/cfg allnoconfig
make -j2 Image >/compile.log 2>&1 || { tail -25 /compile.log; exit 1; }
tar cf /dev/vda arch/riscv/boot/Image .config System.map block/tlcard.c block/tlusb.c block/tlnet.c block/msc.inc /compile.log
sync
echo BUILD_OK
