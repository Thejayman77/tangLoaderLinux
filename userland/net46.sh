#!/bin/bash
set -eu
source userland/env.sh
dest="$root/.work/net46"
if [ ! -d "$dest/busybox-1.37.0" ]; then
    cp -R "$base/src/busybox-1.37.0" "$dest/"
fi
cd "$dest/busybox-1.37.0"
make clean
make allnoconfig
python3 - <<'PY'
import re,pathlib
p=pathlib.Path('.config')
s=p.read_text()
for name in """BUSYBOX STATIC LFS WGET FEATURE_WGET_TIMEOUT FEATURE_WGET_STATUSBAR PING FEATURE_FANCY_PING NSLOOKUP IFCONFIG ROUTE NETSTAT FEATURE_NETSTAT_WIDE SHA256SUM""".split():
    k,_,v=name.partition('=')
    s=re.sub(r'^(?:# )?CONFIG_'+k+r'(?:=| ).*$', 'CONFIG_'+k+'='+(v or 'y'),s,flags=re.M)
p.write_text(s)
PY
yes '' | make oldconfig
make -j2 ARCH=riscv CROSS_COMPILE="$cross" CC="$CC" HOSTCC=cc busybox
"$STRIP" -s busybox -o "$dest/busybox"
