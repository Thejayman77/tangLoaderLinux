"""Replay the 9096 evidence. EX-valid + firing implies an enabled read."""
from pathlib import Path
import struct
def records(path):
    lines=Path(path).read_text().splitlines()
    assert len(lines)==512
    return [struct.unpack('>13I',bytes.fromhex(l))[::-1] for l in lines]

for name in ['watch','watch2']:
    rows=records('evidence/boot5/live/'+name+'.hex')
    a,b,c=rows[507:510]
    assert a[10]==0x407dcff4 and (a[11]>>21)&7==5
    assert b[12]>>10==0x3fd and b[11]>>16&1 and b[6]==0xc0003738
    assert c[0]==0x407c0708 and (c[11]>>17)&15==11 and c[7]==b[6]
    for i,w in enumerate([a,b,c],507):
        assert not (w[11]>>13&1) and w[5]==0xc00037e8
        print(name,i,'EX valid/fire,EA=%d/%d,%08x WE=0 WA=%03x prevRA=%03x raw=%08x B=%08x'%(
            w[11]>>21&1,w[11]>>23&1,w[10],w[12]&1023,w[12]>>10,w[6],w[7]))
ref=Path('evidence/boot6/return-ports.log').read_text().splitlines()
assert ref[-1].split()=='3398728 407c0700 0 3fb 3 f000 1 3fd'.split()
print('Mapped Linux reference',ref[-1])
rows=records('evidence/boot6/live/watch.hex')
for i,be,ex in [(387,1,0),(392,2,0),(397,4,0),(402,8,0),(456,2,0),(493,2,1)]:
    w=rows[i]
    assert w[11]>>13&1 and w[12]&1023==1021 and w[11]&15==be
    assert w[11]>>21&1==ex
    if ex:assert w[10]==0x407dcff4 and w[11]>>23&1
    print('Diagnostic',i,'BE=%x DI=%08x EX valid=%d'%(be,w[4],ex))
