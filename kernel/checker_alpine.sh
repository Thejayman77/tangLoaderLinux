#!/bin/sh
# In an ephemeral Alpine test VM only, inside an empty directory.
set -eu
printf '[options]\n readahead_kb = 0\n' >e2fsck.conf
export E2FSCK_CONFIG="$PWD/e2fsck.conf"
mkdir -p seed; for i in $(seq 1 1024); do echo "$i" >seed/$i; done
for n in 0 1024; do
  test ! -e test.img; truncate -s 16G test.img
  opt=""; if [ "$n" = 1024 ]; then opt="-d seed"; fi
  mke2fs -q -F -t ext4 -b 4096 -i 1048576 -I 256 -m 1 -J size=16 -O none,has_journal,ext_attr,dir_index,filetype,extent,64bit,flex_bg,sparse_super,large_file,huge_file,dir_nlink,extra_isize,metadata_csum -E lazy_itable_init=1,lazy_journal_init=1,nodiscard $opt test.img
  /usr/bin/time -v e2fsck -fp -C 3 test.img 3>progress 2>timing
  grep -E 'Maximum|Exit status' timing
  strace -y -o trace -e read,pread64 e2fsck -fp test.img
  awk '/test.img>/ && $NF>0 {s+=$NF} END{print "read bytes",s}' trace
  wc -l progress
  rm test.img
done
