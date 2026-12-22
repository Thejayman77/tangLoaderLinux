"""Locate PC sequence and value differences against the offline fault control."""
import sys,difflib,struct
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def rows(f):return [l.split() for l in Path(f).read_text().splitlines()]
a,b=rows(root/'evidence/boot4/injected.txt'),rows(sys.argv[1])
kernel=(root/'.work/first-boot/linux.tlx').read_bytes()[20:]
sbi=(root/'.work/opensbi.bin.tangnano20k').read_bytes()
errors=0
for r in b:
    pc=int(r[1],16)
    if r[2]=='trap':
        print(' '.join(r))
        continue
    blob,offset=(kernel,pc-0xc0000000) if pc>=0xc0000000 else (sbi,pc-0x407c0000)
    if 0<=offset<=len(blob)-4:
        expected=struct.unpack_from('<I',blob,offset)[0]
        if expected!=int(r[2],16):
            errors+=1
            print('image difference',' '.join(r),f'expected {expected:08x}')
print('image differences',errors)
for tag,i,j,k,l in difflib.SequenceMatcher(None,[r[1] for r in a],[r[1] for r in b],autojunk=False).get_opcodes():
    print(tag,i,j,k,l)
    if tag=='equal':
        for x,y in zip(a[i:j],b[k:l]):
            if x[2:]!=y[2:]:print(' '.join(y),'control',' '.join(x[2:]))
