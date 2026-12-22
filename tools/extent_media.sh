#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
d=.work/extent-host
mkdir -p "$d"
python3 - <<'PY'
from pathlib import Path
from tools.bundle import bundle
from hashlib import md5
import struct
src=Path('.work/cardboot')
out=Path('.work/extent-host')
data=bundle(*(src.joinpath(p).read_bytes() for p in ['Image','probe.dtb','opensbi.bin.tangnano20k']))
(out/'TLRO.TLX').write_bytes(data)
img=Path('.work/kernel/result/test.ext2').read_bytes()
assert len(img)==1048576
(out/'TLTEST.IMG').write_bytes(img)
for n in [0,2,3,108,174,1024,2047]:
    print('TLRO sector',n,'md5',md5(img[n*512:n*512+512]).hexdigest())
b=bytearray(512)
b[450]=12
struct.pack_into('<II',b,454,2048,131072)
b[510:]=bytes.fromhex('55aa')
with (out/'mbr.img').open('wb') as f:
    f.write(b)
    f.truncate((2048+131072)*512)
PY
disk="$d/mbr.img@@1048576"
mformat -i "$disk" -T 131072 -c 1 -F ::
mcopy -i "$disk" "$d/TLRO.TLX" "$d/TLTEST.IMG" ::
cc -std=c11 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all controller/extent/{extent,media_test}.c -o "$d/media"
"$d/media" "$d/mbr.img" "$d/TLTEST.IMG"
shasum -a 256 "$d/TLRO.TLX" "$d/TLTEST.IMG"
