#!/bin/bash
# New sparse test files only. No devices or controller access.
set -euo pipefail
d=.work/net47
e=$PWD/.work/native/e2fsprogs/1.47.4
export DYLD_LIBRARY_PATH="$e/lib:/opt/homebrew/opt/gettext/lib"
export MKE2FS_CONFIG=/dev/null
test ! -e "$d/tree" && test ! -e "$d/blank.ext4" || exit 1
cp -R .work/root41/tree "$d/"
mkdir "$d/tree/usr/tlnet47"
cp "$d"/{wifi,https,roots} .work/net46/busybox "$d/tree/usr/tlnet47/"
mkfile -n 16g "$d/blank.ext4"
"$e/sbin/mke2fs" -t ext4 -F -b 4096 -i 65536 -I 256 -m 1 -J size=16 -L TLROOT \
 -O none,has_journal,ext_attr,dir_index,filetype,extent,64bit,flex_bg,sparse_super,large_file,huge_file,dir_nlink,extra_isize,metadata_csum \
 -E lazy_itable_init=0,lazy_journal_init=0,nodiscard -d "$d/tree" "$d/blank.ext4"
