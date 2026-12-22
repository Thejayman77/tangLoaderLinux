#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.work/cardwrite"
e2=${E2FSPROGS:-$PWD/../native/e2fsprogs/1.47.4}
export DYLD_LIBRARY_PATH="$e2/lib:/opt/homebrew/opt/gettext/lib"
for name in frozen shutdown; do
    "$e2/sbin/e2fsck" -fn "$name.ext2"
    "$e2/sbin/debugfs" -R 'cat /first' "$name.ext2" >"$name.first"
    "$e2/sbin/debugfs" -R 'cat /blob' "$name.ext2" >"$name.blob"
    python3 - "$name" <<'PY'
from pathlib import Path
import sys
name=sys.argv[1]
assert Path(name+'.first').read_bytes()==(b'before\n' if name=='frozen' else b'before\nafter\n')
assert Path(name+'.blob').read_bytes()==bytes(range(256))*128
print('PASS',name,'file contents and unchanged 32 KiB blob')
PY
done
