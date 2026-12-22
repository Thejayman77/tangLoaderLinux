#!/bin/bash
set -euo pipefail
d=.work/distro59
mkdir -p "$d"
test ! -e "$d/tree" && test ! -e "$d/root.ext4" || exit 1
CLIENT_OUT="$d/fast50" bash userland/client50.sh
.work/userland/bin/rv32-gcc -Wall -Werror -s kernel/net/wifi47.c -o "$d/wifi"
python3 userland/distro/tree.py
TL_ROOT_BUILD=distro59 bash kernel/root/format.sh
TL_ROOT_BUILD=distro59 python3 kernel/root/pack.py
