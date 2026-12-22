#!/bin/bash
set -eu
cd "$(dirname "$0")/../.work/kernel"
mkdir -p add
cp ../../kernel/init add/custom
chmod +x add/custom
cp alpine-minirootfs-3.21.3-aarch64.tar.gz add/root.tar.gz
(cat initramfs-virt; cd add; printf 'custom\nroot.tar.gz\n' | cpio -o -H newc | gzip -1) >vm.gz
for disk in in out; do test -f "$disk.raw" || mkfile -n 32m "$disk.raw"; done
exec qemu-system-aarch64 -machine virt,accel=hvf -cpu host -m 5120 -smp 3 -nographic -no-reboot -kernel vmlinuz-virt -initrd vm.gz -append 'console=ttyAMA0 rdinit=/custom quiet' -netdev user,id=net -device virtio-net-device,netdev=net -drive file=source.raw,format=raw,readonly=on,if=none,id=src -device virtio-blk-device,drive=src -drive file=in.raw,format=raw,readonly=on,if=none,id=in -device virtio-blk-device,drive=in -drive file=../usb77dbg/out.raw,format=raw,if=none,id=out -device virtio-blk-device,drive=out
