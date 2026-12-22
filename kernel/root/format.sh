#!/bin/bash
set -eu
case "${TL_ROOT_BUILD:-root41}" in root41|distro59|distro92|v2root) cd ".work/${TL_ROOT_BUILD:-root41}" ;; *) exit 1 ;; esac
e2=$PWD/../native/e2fsprogs/1.47.4
export DYLD_LIBRARY_PATH="$e2/lib:/opt/homebrew/opt/gettext/lib"
export MKE2FS_CONFIG=/dev/null
test ! -e root.ext4
mkfile -n 16g root.ext4
fixed=()
if [ "${TL_ROOT_BUILD:-}" = v2root ]; then
    # Reproducible V2 root: the UUID the firmware pins (main/linux_setup.h
    # setup_uuid), a fixed hash seed and creation time, and normalized file
    # times. Ownership is set to root after creation (below).
    export E2FSPROGS_FAKE_TIME=1797465600   # 2026-12-17 00:00:00 UTC
    TZ=UTC find tree -exec touch -h -t 202612170000.00 {} +
    fixed=(-U 1e7d8c6c-fb55-4209-9b15-e683b25aca7a -E hash_seed=8a1c6f0e-2b3d-4c5e-9f70-a1b2c3d4e5f6)
fi
"$e2/sbin/mke2fs" "${fixed[@]}" -t ext4 -F -b 4096 -i 65536 -I 256 -m 1 -J size=16 -L TLROOT \
 -O none,has_journal,ext_attr,dir_index,filetype,extent,64bit,flex_bg,sparse_super,large_file,huge_file,dir_nlink,extra_isize,metadata_csum \
 -E lazy_itable_init=0,lazy_journal_init=0,nodiscard -d tree root.ext4
if [ "${TL_ROOT_BUILD:-}" = v2root ]; then
    # mke2fs -d copies the build host's uid/gid and ctime; the guest expects root.
    (cd tree && find . -mindepth 1) | sed 's#^\.##' | while IFS= read -r p; do
        # Host ctime cannot be set with touch; pin it here as well.
        printf 'sif "%s" uid 0\nsif "%s" gid 0\nsif "%s" ctime @1797465600\n' "$p" "$p" "$p"
    done > owner.cmd
    "$e2/sbin/debugfs" -w -f owner.cmd root.ext4 >owner.log 2>&1
    ! grep -qiE "error|not found|cannot" owner.log
fi
"$e2/sbin/dumpe2fs" root.ext4 >map
"$e2/sbin/e2fsck" -fn root.ext4
