#!/bin/bash
set -euo pipefail
d=.work/net47
.work/userland/bin/rv32-gcc -Wall -Werror -s kernel/net/wifi47.c -o "$d/wifi"
bash userland/client47.sh
# Trim public-domain musl SHA-256 to the hashing routines used by the installer.
sed '/^static const unsigned char b64/,$d' .work/userland/src/musl-1.2.5/src/crypt/crypt_sha256.c >"$d/sha.h"
python3 - <<'PY'
import hashlib
from pathlib import Path
d=Path('.work/net47')
files={'busybox':Path('.work/net46/busybox'),'wifi':d/'wifi','https':d/'https','roots':d/'roots'}
payload=b''
with (d/'contents.h').open('w') as f:
 print('static const struct {const char *name; unsigned size; int mode;} files[]={',file=f)
 for name,path in files.items():
    data=path.read_bytes()
    print('{"%s",%d,%s},'%(name,len(data),'0644' if name=='roots' else '0755'),file=f)
    payload+=data
 print('};',file=f)
 h=hashlib.sha256(payload)
 print('static const unsigned char expected[32]={'+','.join(map(str,h.digest()))+'};',file=f)
 print(len(payload),h.hexdigest())
(d/'net47.pkg').write_bytes(payload)
PY
