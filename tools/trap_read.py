"""Check the instrumented board or the same register reads in a Verilator log."""
from pathlib import Path
import sys,struct,time
from sweep import peek,poke,web

names='magic state retired traps wait last_pc mtvec first_vector mepc mcause mtval target decoded first_retired last_line end'.split()
def decode(data):
    r=dict(zip(names,struct.unpack('<16I',data)))
    assert r['magic']==0x39425054 and r['end']==0x39504354
    print(time.strftime('%T'),*(f'{k}={v:08x}' for k,v in r.items()),flush=True)
    return r

def check(items):
    image=(Path(__file__).resolve().parents[1]/'.work/opensbi.bin.tangnano20k').read_bytes()
    diffs=[]
    for j,data in enumerate(items):
        offset=0xc020 if j==0 else 0x9b58+4*(j-1)
        assert len(data)==5 and data[4]==0x90+j
        got=int.from_bytes(data[:4],'little')
        want=struct.unpack_from('<I',image,offset)[0]
        print(f'{0x407c0000+offset:08x} got={got:08x} image={want:08x}',flush=True)
        if got!=want:diffs.append(offset)
    assert j==12
    print('different words',len(diffs),flush=True)
    return diffs

def ram(request):
    def status():return peek(request,0xc80,6)
    s=status()
    assert s[5]==0xd6 and s[2] in (0,4),s
    poke(request,0xc80,0)
    assert status()[0]==0
    poke(request,0xc81,0xa4)
    for i in range(80):
        time.sleep(.2)
        z=status()
        if z[2]==4 and z[4]==(s[4]+1)%256:break
    else:raise RuntimeError(z)
    assert z[:4]==bytes([0,4,4,0])
    fields=struct.unpack('<10I',peek(request,0xc00,40))
    assert max(fields)<65536
    stage,addr,want,got,tag=[a|(b<<16) for a,b in zip(fields[::2],fields[1::2])]
    print(f'stage={stage} address={addr:08x} want={want:08x} got={got:08x} tag={tag:08x}',flush=True)
    assert tag==0x52414d39 and stage==0 and got==want==0xcde2cde0

def inspect(request):
    for i in range(3):
        r=decode(peek(request,0xcc0,64))
        time.sleep(.5)
    print('UART ring',peek(request,0xc00,64)+peek(request,0xc40,64),flush=True)
    def read(j):
        peek(request,0xca0+j,1)
        for _ in range(5):
            result=peek(request,0xc90,5)
            if result[4]==0x90+j:return result
            time.sleep(.05)
        raise RuntimeError((j,result))
    check(read(j) for j in range(13))
    decode(peek(request,0xcc0,64))

if __name__=='__main__':
    a={int(k):int(v) for l in open(sys.argv[1]) if l.startswith('trace ') for _,k,v in [l.split()]}
    r=decode(bytes(a[i] for i in range(1,65)))
    assert r['state']&7==7 and r['mepc']==0x407c7a14 and r['mcause']==2 and r['mtval']==0x3b002573
    assert r['first_vector']==r['target']==r['first_retired']==0x407c9b58 and r['decoded']==0x34102773
    assert not check(bytes(a[315+j*256+x] for x in range(5)) for j in range(13))
