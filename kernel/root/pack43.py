"""Use the installed root and unchanged init, DT and OpenSBI. No installer."""
from pathlib import Path
import hashlib,struct,subprocess,sys,zlib
sys.path.insert(0,'tools')
from bundle import bundle
d=Path('.work/boot43')
old=Path('.work/root41/TLRW.TLX').read_bytes()
assert hashlib.sha256(old).hexdigest()=='fb56e8e16e54388e4a9d26e12ac226ef2572b9004efcc4620ea6b8cae1eb12ec'
k=(d/'result/arch/riscv/boot/Image').read_bytes()
assert max(len(k),struct.unpack_from('<Q',k,16)[0])<=0x300000
assert (d/'result/block/tlcard.c').read_bytes()==Path('kernel/tlcard.c').read_bytes()
b=bundle(k.ljust(0x300000,b'\0')+old[20+0x300000:20+struct.unpack_from('<I',old,8)[0]],
         Path('.work/root41/vex/probe.dtb').read_bytes(),
         Path('.work/root41/vex/opensbi.bin.tangnano20k').read_bytes())
assert len(b)==len(old) and b[20+0x300000:]==old[20+0x300000:]
(d/'TLF43.TLX').write_bytes(b)
print(len(b),hashlib.sha256(b).hexdigest(),hex(zlib.crc32(b)))
t=d/'tuned'
t.mkdir(exist_ok=True)
pos=20
for name,length in zip(['Image','probe.dtb','opensbi.bin.tangnano20k'],struct.unpack_from('<III',b,8)):
 (t/name).write_bytes(b[pos:pos+length]);pos+=length
assert pos==len(b)
