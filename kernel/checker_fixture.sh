#!/bin/bash
set -eu
cd .work/rw38
e2=${E2FSPROGS:-$PWD/../native/e2fsprogs/1.47.4}
export DYLD_LIBRARY_PATH="$e2/lib:/opt/homebrew/opt/gettext/lib"
export MKE2FS_CONFIG=/dev/null
test ! -e blank.ext4
mkfile -n 16g blank.ext4
"$e2/sbin/mke2fs" -t ext4 -F -b 4096 -i 1048576 -I 256 -m 1 -J size=16 \
 -O none,has_journal,ext_attr,dir_index,filetype,extent,64bit,flex_bg,sparse_super,large_file,huge_file,dir_nlink,extra_isize,metadata_csum \
 -E lazy_itable_init=1,lazy_journal_init=1,nodiscard blank.ext4
"$e2/sbin/dumpe2fs" -h blank.ext4
"$e2/sbin/e2fsck" -fn blank.ext4
