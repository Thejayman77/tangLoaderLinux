"""Offline fixture for pinned S3 HTTP responses and the atomic scan."""
from urllib.parse import urlsplit, parse_qs
from sweep import run, measure
import csv, io, struct

meta=bytearray([0,0,0,0,0,0xd6])
def request(method,path):
    if path=='/api/shell':
        return {'msg':'shell v4 (48000 kHz), core id 0x0A, core status 0x0000'}
    url=urlsplit(path)
    q={k:v[0] for k,v in parse_qs(url.query).items()}
    if method=='POST':
        assert url.path=='/api/jtag' and q['ir']=='0x42' and q['bits']=='32' and q['n']=='1'
        word=int(q['dr'],16)
        assert word>>9==(0x25<<15)|0x4c58
        if word&256:
            assert word&0xf8==0xa0
            meta[1:5]=bytes([word&7,4,meta[0],(meta[4]+1)&255])
        else:
            meta[0]=word&127
        return {'in':[0]}
    assert method=='GET' and url.path=='/api/creg'
    addr=int(q['addr'],0)
    n=int(q['n'])
    assert 1<=n<=64
    data=struct.pack('<32I',*range(98304,98272,-1))+meta
    return {'addr':addr,'data':data[addr-3072:addr-3072+n].hex(' ')}

out=io.StringIO()
switches=[]
def announce(message):
    # Verify a notice precedes each switch, including restoration.
    assert ('OFF' in message) == (meta[1]&1==0)
    switches.append(message)
run(request,out,'cold',announce)
assert len(switches)==4
print('PASS four notices before OFF, ON, OFF, ON restoration')
rows=list(csv.reader(io.StringIO(out.getvalue())))
assert len(rows)==517 and rows[1][:5]==['cold','early','1','static','0']
assert rows[2][:5]==['cold','early','1','dynamic','0']
assert all(list(map(int,r[5:]))==list(range(98304,98272,-1)) for r in rows[1:])
assert meta[:4]==bytes([0,4,4,0])
meta[2]=8
try:
    measure(request,0,0)
except RuntimeError as e:
    assert 'locked' in str(e)
else:
    raise AssertionError('locked guest')
print('PASS web fixture, 516 rows, 17-bit counts, sequence wrap, restore and lockout')
from sweep_report import summarize
out.seek(0)
summary=io.StringIO()
summarize(out,summary)
assert summary.getvalue().count('already failing at zero')==128
for r in rows[1:]:
    r[5]='0'
    r[6]=str(int(int(r[4])>=59))
    r[7]=str(int(int(r[4])==8))
out=io.StringIO()
csv.writer(out).writerows(rows)
out.seek(0)
summary=io.StringIO()
summarize(out,summary)
for note in ('clean through nominal 2286 ps','first error between taps 58 and 59','nonmonotonic'):
    assert summary.getvalue().count(note)==4
print('PASS summary, clean, already failing, bracketed and nonmonotonic fixtures')
