"""Check mapped write activity for each polarity at each diagnostic location."""
import sys
from pathlib import Path
from collections import Counter
counts=Counter()
for line in Path(sys.argv[1]).read_text().splitlines():
    port,addr,mask,word=line.split()
    m=int(mask,2 if port=='D' else 16)
    if m in (1,2,4,8):
        counts[port,int(addr,16),m,int(word,16)]+=1
for port in ('D','S'):
    for addr in (0x3fd,0x1fd,0x329):
        for flip in (0,255):
            for offset,m,b,n in [(0,1,232,3),(0,2,55,4),(0,4,0,2),(0,8,192,2),(-1,2,55,1)]:
                key=port,addr+offset,m,(b^flip)*0x01010101
                # SRAM bus strobes span two clocks. D-cache also sees SRAM traffic.
                assert counts[key]==2*n,(key,counts[key])
        print('PASS',port,hex(addr),'both polarities, all four enables and adjacent index')
