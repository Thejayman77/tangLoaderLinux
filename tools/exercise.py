"""Local test bundle. Reuse non-loadable ELF section metadata space in the pinned initramfs."""
from pathlib import Path
from struct import pack,unpack_from
from bundle import bundle
import hashlib
d=Path('.work/exercise')
tlx=Path('.work/first-boot/linux.tlx').read_bytes()
assert hashlib.sha256(tlx).hexdigest()=='7501d84600843c8ba1cebcbf35c8b0d36d9ed83382697f24410fbae119805830'
k,t,s=unpack_from('<III',tlx,8)
image=bytearray(tlx[20:20+k])
h=image.index(b'bin/busybox\0',1229000)-110
assert image[h:h+6]==b'070701'
off=h+124
assert image[off:off+4]==b'\x7fELF'
size=int(image[h+54:h+62],16)
code=(d/'code').read_bytes()
# 32-bit RISC-V static executable with separate RX text and zeroed RW pages.
hdr=pack('<16sHHIIIIIHHHHHH',b'\x7fELF\x01\x01\x01',2,243,1,0x10074,52,0,0,52,32,2,0,0,0)
hdr+=pack('<8I',1,0,65536,65536,116+len(code),116+len(code),5,4096)
hdr+=pack('<8I',1,0,0x11000,0x11000,0,2097152,6,4096)
exe=hdr.ljust(116,b'\0')+code
for j in range(5):
    _,start,_,_,length,*_=unpack_from('<8I',image,off+52+j*32)
    assert start+length<=385776
image[off+32:off+36]=bytes(4)
image[off+46:off+52]=bytes(6)
image[h+54:h+62]=b'%08X'%385776
# Reclaim the fstab heading and redundant whitespace to fit a clear command.
# No relocation outside this portion of the embedded archive.
f=image.index(b'etc/fstab\0')-110
assert image[f:f+6]==b'070701'
v=int(image[f+54:f+62],16)
table=image[f+120:f+120+v]
compact=b''.join(b' '.join(line.split())+b'\n' for line in table.splitlines() if not line.startswith(b'#'))
assert [r.split() for r in table.splitlines()[1:]]==[r.split() for r in compact.splitlines()]
middle=image[f+120+((v+3)&~3):off+385776]
clear=b"#!/bin/sh\necho '\x1b[H\x1b[2J'\n"
def record(name,mode,ino,data):
    header=b'070701'+b''.join(b'%08X'%v for v in (ino,mode,0,0,1,0,len(data),0,0,0,0,len(name)+1,0))
    out=header+name+b'\0'
    return out+bytes(-len(out)%4)+data+bytes(-len(data)%4)
def rebuild(table):
    return record(b'etc/fstab',0o100644,0x7fffe,table)+middle+record(b'bin/check',0o100755,0x7ffff,exe)+record(b'bin/clear',0o100755,0x7fffd,clear)
gap=off+size-f-len(rebuild(compact))
assert gap>=0,gap
image[f:off+size]=rebuild(compact+b'\n'*gap)
assert len(image)==k
(d/'Image').write_bytes(image)
(d/'check').write_bytes(exe)
(d/'linux.tlx').write_bytes(bundle(bytes(image),tlx[20+k:20+k+t],tlx[-s:]))
