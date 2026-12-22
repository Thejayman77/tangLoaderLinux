entries={}
from pathlib import Path
b=Path('.work/cardwrite/Image').read_bytes()[0x300000:]
i=0
for k in range(500):
 if b[i:i+6]!=b'070701':
  i=b.find(b'070701',i)
  if i<0:break
 h=[int(b[i+a:i+a+8],16) for a in range(6,110,8)]
 name=b[i+110:i+109+h[11]].decode()
 j=(i+110+h[11]+3)&~3
 data=b[j:j+h[6]]
 entries[name]=(h[1],data)
 i=(j+h[6]+3)&~3
import os,stat
root=Path('.work/root41/tree')
root.mkdir()
for name,(mode,data) in entries.items():
 if name in ('TRAILER!!!','dev/console','.'): continue
 p=root/name
 assert root.resolve() in p.resolve().parents and p.parent.is_dir() and not p.parent.is_symlink()
 if stat.S_ISDIR(mode): p.mkdir()
 elif stat.S_ISLNK(mode): p.symlink_to(data.decode()); continue
 else:
  assert stat.S_ISREG(mode)
  if name=='bin/session':data=data.replace(b'HOME=/tmp',b'HOME=/root').replace(b'exec /bin/sh',b'cd /root\nexec /bin/sh')
  if name=='bin/bb-extra':data=Path('.work/rw39/userland/busybox').read_bytes()
  if name=='etc/init.d/rcS':
   data=data.replace(b'mount -t devtmpfs devtmpfs /dev\n',b'')
   data+=b'echo "Linux on SD"\ncat /proc/mounts | head -1\nhead -3 /proc/meminfo\n'
  p.write_bytes(data)
 p.chmod(mode&0o777)
(root/'bin/sync').symlink_to('bb-extra')
