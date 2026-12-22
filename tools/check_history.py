"""Replay page reads, validate page tags and compare normal and injected executions."""
import hashlib,sys,tempfile
from pathlib import Path
import history_read as h
root=Path('.work')
def compare(a,b):
    left=a.read_bytes()
    right=b.read_bytes()
    assert len(left)%21==0
    assert right[:len(left)]==left and len(right)-len(left) in (0,21)
    print('PASS',a,b,len(left)//21,'matched, extra records',(len(right)-len(left))//21,hashlib.sha256(left).hexdigest())
compare(root/'handoff/rtl.trace',root/'fast-fixed-3/mapped.trace')
compare(root/'fast-fixed-3/mapped.trace',root/'fast-history-3/good.trace')
vendor=(root/'chip/mapped.trace').read_bytes()
vendor=vendor[:len(vendor)//21*21]
assert len(vendor)>20000*21 and (root/'fast-fixed-3/mapped.trace').read_bytes().startswith(vendor)
print('PASS unmodified vendor prefix',len(vendor)//21,hashlib.sha256(vendor).hexdigest())
path=root/'fast-history-3/history.hex'
lines=path.read_text().splitlines()
ptr=int(lines.pop(0),16)
assert len(lines)==1024 and lines[ptr-1]=='ffffffd00000001dc0108ad2'
meta=0xb40c0000|(ptr<<8)
def poke(request,addr,value):
    global page
    page=value if addr==0xc80 else None
def peek(request,addr,size):
    if addr==0xc88:return meta.to_bytes(4,'little')
    assert addr==0xc40 and size==64
    return b''.join(((meta|page)<<96|int(line,16)).to_bytes(16,'little') for line in lines[4*page:4*page+4])
h.poke=poke;h.peek=peek
with tempfile.TemporaryDirectory() as d:
    out=Path(d)/'test.hex'
    h.capture(None,out)
    assert out.read_bytes()==path.read_bytes() and page is None
print('PASS page replay and fault record')
