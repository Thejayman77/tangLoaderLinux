"""Fail the hardware gate on any bit error or invalid completion report."""
from pathlib import Path
import sys,struct
if not __debug__:raise RuntimeError("checks require Python assertions")
def report(data,split=False):
    assert len(data)==128
    magic,n,bad=struct.unpack_from('<III',data)
    crc,inv,end=struct.unpack_from('<III',data,116)
    assert (magic,n) in [(0x34314354,15),(0x35314354,12),(0x36314354,12)] and end==0x444e4534 and crc^inv==0xffffffff
    if split:assert magic==0x36314354
    if magic==0x36314354:
        print("LR/SC and AMO error masks same=%02x adjacent=%02x evict=%02x"%(bad>>8&255,bad>>16&255,bad>>24))
    s=0;counts=[]
    for b in data[12:116]:
        s=(33*s+b)&0xffffffff
        counts.extend((b&15,b>>4))
    assert s==crc
    print('trials per case',n,'initialization errors',bad&255,'checksum %08x'%crc)
    for i,name in enumerate(('T1','T2','T3-first','T3-second','T4a-word','T4b-word','T4a-load','T4b-load')):
        row=counts[32*i:32*i+32] if i<6 else counts[192+8*(i-6):200+8*(i-6)]
        print(name,'bits 0..%d'%(len(row)-1),*row)
    return not bad and not any(counts)
def ports(path):
    rows=[l.split() for l in path.read_text().splitlines()]
    cases={'T1':(0x140,4,[1,2,0,0],[1,1,0,0]),'T2':(0x1c0,20,[1,2,0,0],[0]*4),
           'T3':(0x280,4,[1,2],[0,0]),'T4a':(0x300,4,[2],[0]),'T4b':(0x380,4,[2],[1])}
    for name,(pc,step,bes,reads) in cases.items():
        times=[]
        for j,(be,re) in enumerate(zip(bes,reads)):
            events=[r for r in rows if int(r[1],16)==0x407c0000+pc+j*step and r[2]=='1']
            assert len(events)==15,(name,j,len(events))
            for t,p,w,wa,m,data,enable,ra in events:
                assert wa==('3fc' if name=='T3' and j else '3fd') and int(m,16)==be
                assert int(data,16)==([0xe8e8,0x3737,0,0xc0c0][j] if len(bes)>1 else 0x3737)
                assert int(enable)==re and (not re or ra=='3fd'),(name,t,p,enable,ra)
            times.append([int(r[0]) for r in events])
        for a,b in zip(times,times[1:]):
            assert all(y-x==step//4 for x,y in zip(a,b)),(name,a,b)
        print('PASS',name,'15 mapped port sequences, simultaneous reads',reads)
if __name__=='__main__':
    if len(sys.argv)>2 and sys.argv[2]!="--split":ports(Path(sys.argv[2]))
    sys.exit(0 if report(Path(sys.argv[1]).read_bytes(),"--split" in sys.argv) else 1)
