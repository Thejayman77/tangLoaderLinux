"""Build Linux with tl0. The echo client is confined to the offline simulation."""
import hashlib,struct,sys,shutil,subprocess as sp
from pathlib import Path
sys.path.insert(0,'tools')
from bundle import bundle
d=Path('.work/usb77')
k_src=d/'kbuild'
base=Path('.work/boot43/tuned')
k=(k_src/'arch/riscv/boot/Image').read_bytes()
offset=(max(len(k),struct.unpack_from('<Q',k,16)[0])+65535)&~65535
assert offset < 0x780000
def node(name,mode,data=b'',major=0,minor=0):
    n=name.encode()+b'\0'
    h=b'070701'+b''.join(b'%08X'%x for x in (1,mode,0,0,1,0,len(data),0,0,major,minor,len(n),0))+n
    return h+bytes(-len(h)%4)+data+bytes(-len(data)%4)
for sim in (False,):
    sp.run(['.work/userland/bin/rv32-gcc','-s','-Wall','-Werror','-DTL_NET47','-I.work/net47','kernel/net/start.c','-o',d/'init'],check=True)
    init=node('dev',0o40755)+node('new',0o40755)+node('dev/console',0o20600,b'',5,1)
    init+=node('init',0o100755,(d/'init').read_bytes())+node('TRAILER!!!',0)
    (d/'Image').write_bytes(k.ljust(offset,b'\0')+init)
    for name in ['opensbi.bin.tangnano20k','probe.dtb']:
        shutil.copyfile(base/name,d/name)
    for field,pos in [('start',offset),('end',offset+len(init))]:
        sp.run(['fdtput','-t','x',d/'probe.dtb','/chosen','linux,initrd-'+field,hex(0x40000000+pos)],check=True)
    if not sim:
        b=bundle(*[(d/f).read_bytes() for f in ('Image','probe.dtb','opensbi.bin.tangnano20k')])
        assert b'PASS tl0 UDP' not in b
        (d/'TLU77.TLX').write_bytes(b)
        print(len(b),hashlib.sha256(b).hexdigest(),hex(offset))
