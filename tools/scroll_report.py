"""Verify end markers and reconcile counter wraps against status-line lengths."""
import ast,sys
from datetime import datetime
from pathlib import Path
log=Path(sys.argv[1]).read_text().splitlines()
if not log[-1].startswith('PASS elapsed'):raise ValueError('missing completion observation')
rows=[]
for line in log[:-1]:
    stamp,n,total,drops,stall,stable,tail=line.split(' ',6)
    rows.append((datetime.fromisoformat(stamp),int(n),int(total),int(drops),int(stall),stable=='True',ast.literal_eval(tail)))
for a,b in zip(rows,rows[1:]):
    assert 0<(b[0]-a[0]).total_seconds()<15
    assert 0<=b[2]-a[2]<12000 and (b[2]-a[2])%65536==(b[1]-a[1])%65536
start=next(i for i,r in enumerate(rows) if r[5] and b'; check\r\n\x1b[H\x1b[2J\r\n' in r[6])
window=rows[start:]
assert window[-1][5] and window[-1][6].endswith(b'PASS\r\n/ # ')
assert not any(r[3] for r in window)
assert all(b[2]>a[2] for a,b in zip(window,window[1:]))
# Each complete pass emits eight groups of four varying lines plus one
# final PASS and prompt after the last pass. The host samples the 16-bit
# TX counter frequently enough to estimate wraps at the observed rate.
lines=b'.64K OK\r\n64K OK\r\n...64K OK\r\n..64K OK\r\n'
bytes_out=window[-1][2]-window[0][2]
passes,extra=divmod(bytes_out-len(b'PASS\r\n/ # '),len(lines)*8)
assert passes>0 and extra==0,(passes,extra)
print('First cleared screen',window[0][0],'completion observed',window[-1][0])
print('Sample span',(window[-1][0]-window[0][0]).total_seconds(),'seconds')
print('Samples',len(window),'UART bytes',bytes_out,'max sampled delta',max(b[2]-a[2] for a,b in zip(window,window[1:])))
print('Estimated complete passes',passes,'verified MiB',2*passes,'scroll lines',passes*32)
print('Dropped keys',window[-1][3],'TX stall cycle counter',window[0][4],'to',window[-1][4])
print('Final stable UART tail',repr(window[-1][6]))
