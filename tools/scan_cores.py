"""Offline screen of local Gowin builds. Report candidates, never edit other trees."""
from pathlib import Path
import collections,re,sys
from check_ram import inventory
base=Path(sys.argv[1]).resolve()
totals=collections.Counter()
unresolved=[]
with Path(sys.argv[2]).open('w') as out:
    for project in ('tangLoader','tangLoaderNES','tangLoaderAtari2600','tangLoaderCoCo2','tangCade','JSJ-DOSPGA-1.0'):
        for f in sorted((base/project).rglob('*.vg')):
            net=f.read_text(errors='replace')
            rows=inventory(net)
            assert len(rows)==len(re.findall(r'^  (?:SDPB|DPB|SP|pROM|ROM)(?:X9)?\s+',net,re.M)),f
            totals[project]+=1
            flagged=[row for row in rows if row[2] in ('mux','selector')]
            status='clear'
            if flagged:
                status='review'
                # DOS OPL shift register spans 54 data bits. Prove two
                # width slices, with identical addresses and clock enables.
                if len(flagged)==2 and all(row[2]=='mux' and 'bits[0]' in row[1] for row in flagged):
                    a,b=[row[3] for row in flagged]
                    pins=('ADA','ADB','CLKA','CLKB','CEA','CEB','OCE')
                    same=all(len({re.search(r'\.'+pin+r'\(([^)]+)\)',p)[1] for p in (a,b)})==1 for pin in pins)
                    if same and 'sl_I[2:0]' in a and 'sl_I[3]' in b:
                        status='OPL-width-pair'
                if status=='review':unresolved.append(str(f))
            print(f.relative_to(base),len(rows),status,*(r[1]+':'+r[2] for r in rows if r[2]!='direct'),sep='\t',file=out)
print(totals,'review',unresolved)
