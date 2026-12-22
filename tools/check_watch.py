"""Reject disabled ports, incorrect mapped history, or a non-discriminating control."""
from pathlib import Path
import re,sys,contextlib,io
from check_ram import inventory
from shadow_read import decode
mode=sys.argv[1]
base=Path('.work')/mode
net=(base/'gateware/impl/gwsynthesis/project.vg').read_text()
blocks=inventory(net)
for name,count,bits in (('hist_ram',6,16),('event_ram',13,32)):
    rows=[r for r in blocks if r[1].endswith('.'+name)]
    assert len(rows)==count
    for k,n,r,c,p in rows:
        assert k=='SDPB' and r=='direct' and f'.BIT_WIDTH_0={bits};' in p and f'.BIT_WIDTH_1={bits};' in p
        assert '.ADB({page[' in c and '.ADA({ptr[' in c
        for pin in ('CEA','CEB'):
            assert re.search(r'\.'+pin+r'\(([^)]+)\)',c)[1] not in ('VCC','GND')
    print('PASS active ports',count,name)
if '--ports' in sys.argv:sys.exit()
d=Path('.work')/('fast-'+mode)
assert (d/'good.trace').read_bytes()==Path('.work/fast-history-3/good.trace').read_bytes()
print('PASS normal retirement trace')
pages=(d/'pages.hex').read_text().splitlines()
ptr=int(pages.pop(0),16)
events=(d/'events.hex').read_text().splitlines()
assert len(pages)==512 and events[-512:]==pages[ptr:]+pages[:ptr]
print('PASS 512 mapped pages verified against RAM inputs')
for file,word in [('good.hex','c00037e8'),('events.hex','c00037a8')]:
    buf=io.StringIO()
    with contextlib.redirect_stdout(buf):decode((d/file).read_text().splitlines())
    text=buf.getvalue()
    restore=text.rsplit('pc=407c0708 WB',1)[1].splitlines()[0]
    assert f'hit=1 B={word} shadow=c00037e8' in restore,restore
    print(file,restore)
