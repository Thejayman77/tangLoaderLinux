#!/bin/bash
# Local sparse test volume only. No devices.
set -euo pipefail
cd "$(dirname "$0")/.."
base="$PWD/.work/native"
prefix="$base/e2fsprogs/1.47.4"
mkdir -p "$base/fixture" evidence/native
python3 - <<'PY'
from pathlib import Path
d=Path('.work/native')
(d/'fixture/proof').write_text('TL-CARD-OK\n')
(d/'fixture/blob').write_bytes(bytes(range(256))*128)
with (d/'simulation.ext2').open('xb') as f:f.truncate(16<<30)
PY
export DYLD_LIBRARY_PATH="$prefix/lib:/opt/homebrew/opt/gettext/lib"
export MKE2FS_CONFIG="$prefix/.bottle/etc/mke2fs.conf"
"$prefix/sbin/mke2fs" -t ext2 -b 4096 -i 65536 -m 1 -E lazy_itable_init=0,nodiscard -L TLINUX -d "$base/fixture" "$base/simulation.ext2"
"$prefix/sbin/e2fsck" -fn "$base/simulation.ext2"
