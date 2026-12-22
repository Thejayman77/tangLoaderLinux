from pathlib import Path
import hashlib, struct, subprocess, sys
sys.path.insert(0, 'tools')
from bundle import bundle

base=Path('.work/userland')
vga=sys.argv[1:]==['--vga']
assert vga or len(sys.argv)==1
out=Path('.work/expanded-vga' if vga else '.work/expanded')
out.mkdir(exist_ok=True)
src=Path('.work/first-boot/linux.tlx').read_bytes()
assert hashlib.sha256(src).hexdigest()=='7501d84600843c8ba1cebcbf35c8b0d36d9ed83382697f24410fbae119805830'
k,t,s=struct.unpack_from('<III',src,8)
archive=bytearray()
def add(name,data=b'',mode=0o40755):
    name=name.encode()+b'\0'
    archive.extend(b'070701'+b''.join(b'%08X'%v for v in
        (len(archive)+1,mode,0,0,1,0,len(data),0,0,0,0,len(name),0)))
    for part in (name,data):
        archive.extend(part)
        archive.extend(bytes(-len(archive)%4))
entry=Path('userland/tl128.ti').read_text()
if vga:entry=entry.replace('cols#128, lines#32','cols#80, lines#30')
(out/'terminal.ti').write_text(entry)
subprocess.run(['tic','-o',out/'ti',out/'terminal.ti'],check=True)
ti=next((out/'ti').glob('*/tl128')).read_bytes()
for directory in ('usr','usr/share','usr/share/terminfo'):
    add(directory)
for prefix in ('74','t'):
    path='usr/share/terminfo/'+prefix
    add(path)
    add(path+'/tl128',ti,0o100644)
for name in ('nano','busybox'):
    binary=(base/name).read_bytes()
    if name=='busybox' and b'\0sync\0' not in binary:
        raise SystemExit('Run bash userland/extra.sh to rebuild BusyBox with sync')
    assert binary[:6]==b'\x7fELF\x01\x01' and struct.unpack_from('<H',binary,18)[0]==243
    add('bin/'+('bb-extra' if name=='busybox' else name),binary,0o100755)
for name in 'awk clear cmp cut find grep md5sum printf sed seq sort stty sync tail tr vi wc yes'.split():
    add('bin/'+name,b'bb-extra',0o120777)
add('etc/inittab',b'::sysinit:/etc/init.d/rcS\nconsole::respawn:/sbin/getty -L -n -l /bin/session console 0 tl128\n',0o100644)
session=b'#!/bin/sh\nexport TERM=tl128 HOME=/tmp LINES=32 COLUMNS=128\nstty rows 32 cols 128\nexec /bin/sh\n'
if vga:session=session.replace(b'LINES=32 COLUMNS=128',b'LINES=30 COLUMNS=80').replace(b'rows 32 cols 128',b'rows 30 cols 80')
add('bin/session',session,0o100755)
add('TRAILER!!!',mode=0)
offset=0x200000
assert max(k,struct.unpack_from('<Q',src,20+16)[0])<=offset
dtb=out/'probe.dtb'
dtb.write_bytes(src[20+k:20+k+t])
for key,addr in [('start',offset),('end',offset+len(archive))]:
    subprocess.run(['fdtput','-t','x',dtb,'/chosen','linux,initrd-'+key,format(0x40000000+addr,'x')],check=True)
image=src[20:20+k].ljust(offset,b'\0')+archive
(out/'Image').write_bytes(image)
(out/'opensbi.bin.tangnano20k').write_bytes(src[-s:])
data=bundle(image,dtb.read_bytes(),src[-s:])
(out/'linux.tlx').write_bytes(data)
print(len(data),hashlib.sha256(data).hexdigest())
