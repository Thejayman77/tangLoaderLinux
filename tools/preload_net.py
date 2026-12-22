"""Only change ROM initialization in a disposable copy for vendor simulation."""
from pathlib import Path
import re,struct,sys
out=Path(sys.argv[2] if len(sys.argv)>2 else '.work/chip')
out.mkdir(exist_ok=True)
d=Path('.work/first-boot/linux.tlx').read_bytes()
_,magic,k,t,s=struct.unpack_from('<I4s3I',d)
assert magic==b'TLX1' and k+t+s+20==len(d) and d[-s:]==Path('.work/opensbi.bin.tangnano20k').read_bytes()
with open(out/'preload.hex','w') as f:
    for start,size in [(0,k),(0x780000,t),(0x7c0000,s)]:
        print('@%x'%(start//4),file=f)
        f.writelines('%08x\n'%w for w, in struct.iter_unpack('<I',d[20:20+size]))
        d=d[size:]
# Select hardware DFII, mask interrupts, fence, enter the original firmware.
words=[0xf00022b7,0x00100313,0x0062a023,0x30047073,0x30401073,0x18001073,
       0x0330000f,0x0000100f,0x00000513,0x407805b7,0x407c02b7,0x00028067,0,0,0,0]
net=Path(sys.argv[1]).read_text()
for j in range(2):
    data=struct.pack('<8I',*words[j*8:j*8+8])[::-1].hex()
    net,n=re.subn(r"(?<=rom_rom_0_0_s.INIT_RAM_0%d=256'h)[a-fA-F0-9]{64}"%j,data,net)
    assert n==1
(out/'sim.vg').write_text(net)
(out/'handoff.hex').write_text(''.join(f'{w:08x}\n' for w in words))
