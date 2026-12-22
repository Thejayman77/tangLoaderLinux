"""Compare mapped plane writes against an independent model of the boot transcript."""
from pathlib import Path
import sys
folder=Path(sys.argv[1])
width,height=(80,30) if '--vga' in sys.argv else (128,32)
bottom=height-1
stream=(folder/'uart.bin').read_bytes()
rows=(folder/'plane.log').read_text().splitlines()
marker,view=rows.pop().split()
assert marker=='view'
assert len(stream)>1400 and stream.endswith(b'SBI specifi')
events=[(i,32) for i in range(4096)]
line=col=0
def newline():
    global line
    line+=1
    if line>=height:events.extend(((line%32)*128+x,32) for x in range(128))
for b in stream:
    if b==13:col=0
    elif b==10:newline()
    else:
        assert 32<=b<127
        if col==width:
            col=0
            newline()
        events.append(((line%32)*128+col,b))
        col+=1
assert len(events)==len(rows),(len(events),len(rows))
for j,(row,want) in enumerate(zip(rows,events)):
    got=tuple(int(v,16) for v in row.split())
    assert got==want,(j,got,want)
assert int(view,16)==(1<<17)|((line-bottom)%32<<12)|(bottom<<7)|col
print('PASS',len(stream),'accepted UART bytes,',len(events),'mapped writes,',line-bottom,'scrolls, final top and cursor')
