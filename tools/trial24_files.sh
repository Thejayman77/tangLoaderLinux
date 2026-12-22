#!/bin/bash
# Caller must identify an unmounted disposable FAT32 partition beforehand.
# Do not replace existing files or format a filesystem.
set -euo pipefail
cd "$(dirname "$0")/.."
image=${1:?mtools target required}
d=.work/trial24
files=(LANES.TLX TLRO.TLX TLTEST.IMG)
sources=(.work/lanes/lanes.tlx .work/extent-host/TLRO.TLX .work/extent-host/TLTEST.IMG)
grep ' .work/lanes/lanes.tlx$' evidence/boot12/sha256.txt | shasum -a 256 -c -
shasum -a 256 -c evidence/storage4/sha256.txt
mdir -i "$image" ::/
for name in "${files[@]}";do
    if mdir -i "$image" "::/$name" >/dev/null 2>&1;then echo "Already present: $name";exit 1;fi
done
for i in 2 0 1;do
    name=${files[$i]}
    mcopy -n -i "$image" "${sources[$i]}" "::/$name"
    mcopy -i "$image" "::/$name" - | cmp - "${sources[$i]}"
    mshowfat -i "$image" "::/$name"
done
mdir -i "$image" ::/
