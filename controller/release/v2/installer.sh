#!/bin/bash
# Build the V2 fresh installer (INSTALL.TLX) reproducibly into .work/v2root.
# Uses the CP99 recovery session (controller/release/v2/session via root.py),
# a fixed filesystem UUID/hash seed/time and root ownership. Prints the four
# values main/lease.c pin_INSTALL and main/linux_setup.h setup_uuid check.
set -eo pipefail
cd "$(dirname "$0")/../../.."
export TL_ROOT_BUILD=v2root
d=.work/v2root
test ! -e "$d"
mkdir -p "$d"
python3 userland/distro/tree.py > "$d/base.log"
python3 controller/release/v2/root.py
cmp controller/release/v2/session "$d/tree/bin/session"
bash kernel/root/format.sh > "$d/fs.log" 2>&1
python3 kernel/root/pack.py
head -c 2048 "$d/root.ext4" > "$d/sb.fixture"   # superblock for host tests
rm -f "$d/root.ext4"
python3 - "$d/INSTALL.TLX" "$d/map" <<'PY'
import hashlib, struct, sys, uuid
b = open(sys.argv[1], 'rb').read()
u = next(l.split()[-1] for l in open(sys.argv[2]) if l.startswith('Filesystem UUID'))
print('length', len(b))
print('body', struct.unpack('<I', b[:4])[0])
print('digest', ','.join(map(str, hashlib.sha256(b).digest())))
print('uuid', ','.join(map(str, uuid.UUID(u).bytes)))
print('sha256', hashlib.sha256(b).hexdigest())
PY
