"""Run CP35's normal editor initramfs with the ext4 kernel and real Nano block driver."""
from pathlib import Path
import struct,subprocess,shutil
d=Path('.work/rw39/mount2')
d.mkdir(exist_ok=True)
base=Path('.work/cardwrite/Image').read_bytes()[0x300000:]
i=base.rindex(b'etc/init.d/rcS\0')
h=base.rindex(b'070701',0,i)
n=int(base[h+54:h+62],16)
start=(i+len(b'etc/init.d/rcS\0')+3)&~3
rc=base[start:start+n]
assert b'dirty_bytes' in rc
rc+=b'''set -e
echo BEFORE
head -3 /proc/meminfo
mount -t ext4 -o data=ordered,noinit_itable /dev/tlcard /mnt || exit 1
echo MOUNTED
head -3 /proc/meminfo
cat /proc/mounts
echo test39 >/mnt/probe39
/profile_sync
cat /mnt/probe39
echo SYNCED
head -3 /proc/meminfo
echo CHECK_OK
'''
new=base[:h+54]+b'%08X'%len(rc)+base[h+62:start]+rc+bytes(-len(rc)%4)+base[(start+n+3)&~3:]
entry=new.rindex(b'070701',0,new.rindex(b'TRAILER!!!'))
code=Path('.work/rw39/profile_sync').read_bytes()
name=b'profile_sync\0'
hdr=b'070701'+b''.join(b'%08X'%x for x in (777,0o100755,0,0,1,0,len(code),0,0,0,0,len(name),0))+name
new=new[:entry]+hdr+bytes(-len(hdr)%4)+code+bytes(-len(code)%4)+new[entry:]
image=Path('.work/rw39/nano/Image').read_bytes()
assert max(len(image),struct.unpack_from('<Q',image,16)[0])<=0x300000
(d/'Image').write_bytes(image.ljust(0x300000,b'\0')+new)
for file in ['probe.dtb','opensbi.bin.tangnano20k']:shutil.copy(Path('.work/cardwrite')/file,d/file)
subprocess.run(['fdtput','-t','x',d/'probe.dtb','/chosen','linux,initrd-end',hex(0x40300000+len(new))],check=True)
if not (d/'blank.ext4').exists():(d/'blank.ext4').symlink_to('../pop/pop.ext4')
