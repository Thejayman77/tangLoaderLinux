"""Check the two frozen hardware runs against the unmodified and E8->38 simulations."""
from pathlib import Path
from struct import unpack_from
root=Path(__file__).resolve().parents[1]
d=root/'evidence/boot5/live'
def ring(path):
    rows=path.read_text().splitlines()
    p=int(rows.pop(0),16)
    assert len(rows)==1024 and p<1024
    return rows[p:]+rows[:p]
a=ring(d/'board.hex')
assert a==ring(d/'repeat.hex')
assert (d/'watch.txt').read_bytes()==(d/'watch2.txt').read_bytes()
print('PASS identical decoded events and ordered retirement history')
def check(path):
    rows=path.read_text().splitlines()
    assert len(rows)==512
    def row(i):return unpack_from('>13I',bytes.fromhex(rows[i]))[::-1]
    for j,byte in enumerate([0xe8,0x37,0,0xc0]):
        ea,f=row(497+j)[10:12]
        assert f>>21&7==7 and ea==0x407dcff4+j and f>>24==byte
        pc,eff,pa,store,di,shadow,raw,b,bd,ba,ex,f,idx=row(499+j)
        assert eff==pa==ea and pc==0x407c671c+j*4 and store==di==byte*0x1010101
        assert f>>17&15==15 and f>>12&3==2 and f&255==(17<<j) and idx&1023==1021
        bd,ba,ex,f=row(503+j)[8:12]
        assert ba==0x407dcff4 and bd==di and f>>14&3==3 and f>>8&15==1<<j
    print(path.name,'PASS four CPU store operands, L1 write data and masks, completed Wishbone writes')
    for i in (500,501,508,509):
        pc,eff,pa,store,di,shadow,raw,b,bd,ba,ea,f,idx=row(i)
        assert idx>>10==1021 and f>>16&1 and shadow==0xc00037e8
        print(i,f'pc={pc:08x} shadow={shadow:08x} raw={raw:08x} B={b:08x}')
    assert pc==0x407c0708 and eff==pa==0x407dcff4 and f>>17&15==11
    assert raw==b==0xc0003738 and not any(row(i)[11]>>13&1 and row(i)[12]&1023==1021 for i in range(503,510))
    print('PASS retiring load hit, no intervening L1 write to index 3FD')
for name in ['watch.hex','watch2.hex']:check(d/name)
def retire(row):
    val,ins,flags=unpack_from('>III',bytes.fromhex(row))
    assert not flags&2
    return '%08x %02x %08x'%(flags&~3,(ins>>7)&31 if flags&1 else 0,val if flags&1 else 0)
hw=[retire(r) for r in a if not int(r,16)&2]
assert len(hw)==1022
for mode in ['fast-shadow-4/good.trace','replay13/one.trace','replay13/mapped.trace']:
    rows=(root/'.work'/mode).read_text().splitlines()
    i=rows.index('c011397c 01 c0113980')-hw.index('c011397c 01 c0113980')
    ref=rows[i:i+len(hw)]
    assert len(ref)==len(hw)
    delta=[(j,x,y) for j,(x,y) in enumerate(zip(hw,ref)) if x!=y]
    print(mode,len(delta),'mismatches',delta[:4])
    expected=[(990,'407c06b4 0b 00000000','407c06b4 0b 00000002'),
              (1011,'407c0708 05 c0003738','407c0708 05 c00037e8')]
    assert delta==expected[:2 if mode.startswith('fast') else 1 if 'one' in mode else 0]
print('PASS all 1022 retirements match two-word control')
