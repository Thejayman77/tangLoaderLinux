"""Run the updated BusyBox applet on a throwaway RV32 snapshot."""
from pathlib import Path
from profile_virt import run
root=Path('.work/rw39').resolve()
def entry(name,mode,content=b''):
    name=name.encode()+b'\0'
    head=b'070701'+b''.join(b'%08X'%x for x in (1,mode,0,0,1,0,len(content),0,0,5 if mode==0o20600 else 0,1 if mode==0o20600 else 0,len(name),0))+name
    return head+bytes(-len(head)%4)+content+bytes(-len(content)%4)
init=entry('dev',0o40755)+entry('mnt',0o40755)+entry('bin',0o40755)
init+=entry('bin/bb-extra',0o100755,(root/'userland/busybox').read_bytes())+entry('bin/sync',0o120777,b'bb-extra')
base=Path('.work/expanded/Image').read_bytes()
init=base[1226644:1621732]+init+entry('dev/console',0o20600)
init+=entry('init',0o100755,b'''#!/bin/sh
set -e
mount -t devtmpfs devtmpfs /dev
mount -t ext4 -o data=ordered,noinit_itable /dev/vda /mnt
echo cp39 >/mnt/test
/bin/sync
umount /mnt
mount -t ext4 -o ro /dev/vda /mnt
[ "$(cat /mnt/test)" = cp39 ]
echo CHECK_OK
while :;do sleep 1;done
''')+entry('TRAILER!!!',0)
run('pop',init)
