"""Static candidate screen. Only a trace or a protocol proof can establish cadence."""
from pathlib import Path
from check_ram import ram
import re,sys,collections
def bits(expr):
    for field in expr.strip('{} ').split(','):
        m=re.fullmatch(r'(.*)\[(\d+):(\d+)\]',field.strip())
        if not m:yield field.strip();continue
        a,b=int(m[2]),int(m[3])
        step=1 if b>a else -1
        for i in range(a,b+step,step):yield f'{m[1]}[{i}]'
def scan(net):
    count=0
    modules=list(re.finditer(r'^module (\S+)',net,re.M))
    idx=0
    for m in ram.finditer(net):
        k,n,ports,params=m.groups()
        if not k.startswith(('SDPB','SP','DPB')):continue
        count+=1
        while idx+1<len(modules) and modules[idx+1].start()<m.start():idx+=1
        pins=dict(re.findall(r'\.(\w+)\(([^)]*)\)',ports))
        for port in ([''] if k.startswith('SP') else ['A'] if k.startswith('SDPB') else ['A','B']):
            suffix={'':'','A':'_0','B':'_1'}[port]
            width=re.search(r'\.BIT_WIDTH'+suffix+r'=(\d+);',params)
            if not width:
                yield ('unknown',modules[idx][1],k,n,port,'width');continue
            w=int(width[1])
            if w<16:continue
            en=pins.get('WRE'+port,'VCC')
            ce=pins['CE'+port]
            if 'GND' in (en,ce):continue
            address=list(bits(pins['AD'+port]))
            if len(address)!=14:
                yield ('unknown',modules[idx][1],k,n,port,'address');continue
            masks=address[-(4 if w>=32 else 2):]
            if len(set(masks))==1:continue
            kind='fixed' if set(masks)<={'GND','VCC'} else 'dynamic'
            yield (kind,modules[idx][1],k,n,port,str(w),ce,en,','.join(masks))
    assert count==len(re.findall(r'^  (?:SDPB|DPB|SP)(?:X9)?\s+',net,re.M))
if __name__=='__main__':
    root=Path(sys.argv[1])
    paths=[root] if root.is_file() else [line.split('\t')[0] for line in Path('evidence/boot3/scan.tsv').read_text().splitlines()]
    for path in paths:
        rows=list(scan((root if root.is_file() else root/path).read_text(errors='replace')))
        if not rows:print(path,'none',sep='\t')
        for row in rows:print(path,*row,sep='\t')
