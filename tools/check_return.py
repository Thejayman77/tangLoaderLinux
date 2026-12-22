"""Compare real retirements with the unmodified kernel. Reconstruct intended memory addresses."""
from pathlib import Path
from struct import unpack_from
from itertools import islice
root=Path(__file__).resolve().parents[1]
live=root/'evidence/boot4/live'
def ring(path):
    data=path.read_text().splitlines()
    pos=int(data.pop(0),16)
    assert len(data)==1024
    print(path.name,'next index',pos)
    return [tuple(int(line[i:i+8],16) for i in (16,8,0)) for line in data[pos:]+data[:pos]]
hw=ring(live/'board.hex')
assert hw==ring(live/'repeat.hex')
print('PASS identical ordered histories')
kernel=(root/'.work/first-boot/linux.tlx').read_bytes()[20:]
sbi=(root/'.work/opensbi.bin.tangnano20k').read_bytes()
regs={0:0}
addr=0x407dcff4
ret=[]
for i,(flags,op,val) in enumerate(hw):
    pc=flags&~3
    if flags&2:
        print(f'{i:04} trap pc={pc:08x} priv={op>>4} cause={op&15} tval={val:08x}')
        continue
    blob,base=(kernel,0xc0000000) if pc>=0xc0000000 else (sbi,0x407c0000)
    assert pc>=base and unpack_from('<I',blob,pc-base)[0]==op,(i,pc)
    rd=(op>>7)&31 if flags&1 else 0
    ret.append((i,(pc,rd,val if flags&1 else 0)))
    rs1=(op>>15)&31
    store=op&127==35
    if op&127 in (3,35) and rs1 in regs:
        imm=((op>>25)<<5|(op>>7)&31) if store else op>>20
        effective=(regs[rs1]+((imm^2048)-2048))&0xffffffff
        if effective&~3==addr:
            v=regs[(op>>20)&31] if store else val
            size=1<<((op>>12)&3)
            print(f'{i:04} pc={pc:08x} {"store operand" if store else "load result"} addr={effective:08x} size={size} value={v&((1<<(8*size))-1):0{size*2}x}')
    if rd:regs[rd]=val
print('PASS',len(ret),'retired instruction encodings match images')
for ref in ['handoff/rtl.trace','fast-history-3/good.trace']:
    with (root/'.work'/ref).open() as f:
        for line_no,line in enumerate(f,1):
            if line.startswith('c011397c '):break
        start=line_no-next(n for n,(_,r) in enumerate(ret) if r[0]==0xc011397c)
        f.seek(0)
        rows=[tuple(int(x,16) for x in l.split()) for l in islice(f,start-1,start-1+len(ret))]
    changes=[(i,r,w) for (i,r),w in zip(ret,rows) if r!=w]
    print(ref,'start line',start)
    for i,r,w in changes[:2]:
        print(f'{i:04} actual %08x x%d %08x expected %08x x%d %08x'%(*r,*w))
    assert changes[0]==(818,(0x407c0708,5,0xc00037a8),(0x407c0708,5,0xc00037e8))
    assert changes[1][0]==829
with (root/'.work/bit-control/rtl.trace').open() as f:
    rows=[tuple(int(x,16) for x in l.split()) for l in islice(f,start-1,None)]
assert rows==[r for i,r in ret]
print('PASS single-bit control matches all',len(rows),'retirements on PC, destination and write data')
assert 'fault sepc=c0108ad0 cause=13 stval=00000000' in (root/'.work/bit-control/return.trace').read_text()
print('PASS sepc, cause and stval')
