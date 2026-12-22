#!/bin/bash
set -eu
source userland/env.sh
dest="$root/.work/distro59"
mkdir -p "$dest"
cd "$dest"
test -d busybox-1.37.0 || tar xf "$base/src/busybox-1.37.0.tar.bz2"
cd busybox-1.37.0
make allnoconfig
python3 - "$root/userland/distro/applets" <<'PY'
from pathlib import Path
import sys,re
p=Path('.config')
s=p.read_text()
for name in Path(sys.argv[1]).read_text().split():
    k,_,v=name.partition('=')
    s,n=re.subn(r'^(?:# )?CONFIG_'+k+r'(?:=| ).*$', 'CONFIG_'+k+'='+(v or 'y'),s,flags=re.M)
    if not n: print("missing option",k)
p.write_text(s)
PY
yes '' | make oldconfig
make -j2 ARCH=riscv CROSS_COMPILE="$cross" CC="$CC" HOSTCC=cc busybox
make busybox.links
"$STRIP" -s busybox -o "$dest/busybox"
