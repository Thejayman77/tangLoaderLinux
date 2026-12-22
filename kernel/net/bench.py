"""Run on the FF12 simulator with a private overlay. No hardware access."""
from pathlib import Path
import struct, subprocess as sp, shutil
d = Path('.work/net45')
base = Path('.work/boot43/tuned')
ev = Path('evidence/net45')
k = (d/'result/arch/riscv/boot/Image').read_bytes()
used = max(len(k), struct.unpack_from('<Q', k, 16)[0])
offset = (used + 65535) & ~65535
print('kernel bytes', len(k), 'reserved', used, 'initrd offset', hex(offset), flush=True)
sp.run(['.work/userland/bin/rv32-gcc','-s','-Wall','-Werror','kernel/net/loopback.c','-o',d/'init'], check=True)
def node(name, mode, data=b'', major=0, minor=0):
    n = name.encode()+b'\0'
    h = b'070701'+b''.join(b'%08X'%x for x in (1,mode,0,0,1,0,len(data),0,0,major,minor,len(n),0))+n
    return h+bytes(-len(h)%4)+data+bytes(-len(data)%4)
init = node('dev',0o40755)+node('new',0o40755)+node('dev/console',0o20600,b'',5,1)
init += node('init',0o100755,(d/'init').read_bytes())+node('TRAILER!!!',0)
assert offset + len(init) < 0x780000
(d/'Image').write_bytes(k.ljust(offset,b'\0')+init)
for name in ['opensbi.bin.tangnano20k','probe.dtb']:
    shutil.copyfile(base/name,d/name)
for field,pos in [('start',offset),('end',offset+len(init))]:
    sp.run(['fdtput','-t','x',d/'probe.dtb','/chosen','linux,initrd-'+field,hex(0x40000000+pos)],check=True)
disk=d/'blank.ext4'
if not disk.exists(): disk.symlink_to('../root41/root.ext4')
with (ev/'boot.log').open('wb') as log, (ev/'boot.stats').open('wb') as stats:
    sp.run([(base/'obj_dir/Vcpu').resolve()],cwd=d,stdout=log,stderr=stats,check=True,timeout=450)
log=(ev/'boot.log').read_text()
assert 'PASS IPv4 TCP loopback' in log and '~ # ' in log
print(log[-630:])
