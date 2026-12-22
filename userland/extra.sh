#!/bin/bash
set -eu
source userland/env.sh
cd "$base/src/busybox-1.37.0"
make allnoconfig
python3 - <<'PY'
import re,pathlib
p=pathlib.Path('.config')
s=p.read_text()
for name in """BUSYBOX STATIC LFS SYNC VI FEATURE_VI_COLON FEATURE_VI_USE_SIGNALS FEATURE_VI_SEARCH FEATURE_VI_YANKMARK FEATURE_VI_READONLY FEATURE_VI_DOT_CMD FEATURE_VI_SETOPTS FEATURE_VI_SET FEATURE_VI_WIN_RESIZE FEATURE_VI_UNDO FEATURE_VI_MAX_LEN=4096 CLEAR GREP FIND FEATURE_FIND_NAME FEATURE_FIND_TYPE FEATURE_FIND_MTIME MD5SUM FEATURE_MD5_SHA1_SUM_CHECK WC CMP YES SORT TR CUT STTY PRINTF SED AWK TAIL SEQ""".split():
    k,_,v=name.partition('=')
    s=re.sub(r'^(?:# )?CONFIG_'+k+r'(?:=| ).*$', 'CONFIG_'+k+'='+(v or 'y'),s,flags=re.M)
p.write_text(s)
PY
yes '' | make oldconfig
make -j2 ARCH=riscv CROSS_COMPILE="$cross" CC="$CC" HOSTCC=cc busybox
"$STRIP" -s busybox -o "$base/busybox"
