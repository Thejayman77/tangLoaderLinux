#!/bin/bash
# Private sparse file only. Put a committed transaction for a probe file
# in the journal without updating its home block.
set -eu
cd .work/rw38
mkdir replay
cd replay
cp -c ../blank.ext4 blank.ext4
cp ../normal/{Image,probe.dtb,opensbi.bin.tangnano20k} .
e2=${E2FSPROGS:-$PWD/../../native/e2fsprogs/1.47.4}
export DYLD_LIBRARY_PATH="$e2/lib:/opt/homebrew/opt/gettext/lib"
dbg="$e2/sbin/debugfs"
python3 -c 'open("before","wb").write(b"B"*4096);open("after","wb").write(b"A"*4096)'
"$dbg" -w -R 'write before /probe' blank.ext4
block=$("$dbg" -R 'bmap /probe 0' blank.ext4)
test "$block" -gt 0
printf 'journal_open\njournal_write -b %s after\njournal_close\n' "$block" >ops
"$dbg" -w -f ops blank.ext4
"$e2/sbin/dumpe2fs" -h blank.ext4 |grep -E 'features|Journal start'
"$dbg" -R 'cat /probe' blank.ext4 |cmp - before
"$e2/sbin/dumpe2fs" -h blank.ext4 | grep needs_recovery
../obj_dir/Vcpu >replay.log 2>replay.stats
