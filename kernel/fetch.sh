#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .work/kernel
(
cd .work/kernel
base=https://dl-cdn.alpinelinux.org/alpine/v3.21/releases/aarch64
for url in "$base/netboot/vmlinuz-virt" "$base/netboot/initramfs-virt" "$base/alpine-minirootfs-3.21.3-aarch64.tar.gz" https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-6.12.tar.xz; do
    test -f "${url##*/}" || curl -fL --retry 3 -O "$url"
done
shasum -a 256 -c <<'SUM'
9e24e2ae4db247fe7f05034b7b2d351a0c8b1e5cb0f174e58789476493fd0b97  vmlinuz-virt
a42207383e03b28cc32e7856932885c66276c3d4caf633637a03ca1086f16344  initramfs-virt
ead8a4b37867bd19e7417dd078748e2312c0aea364403d96758d63ea8ff261ea  alpine-minirootfs-3.21.3-aarch64.tar.gz
b1a2562be56e42afb3f8489d4c2a7ac472ac23098f1ef1c1e40da601f54625eb  linux-6.12.tar.xz
SUM
test -f source.raw || dd if=linux-6.12.tar.xz of=source.raw bs=512 conv=sync
test -f in.raw || mkfile -n 32m in.raw
)
bash kernel/send.sh
