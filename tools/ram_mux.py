"""Find direct muxes of pipelined RAM outputs and the depth-split signature."""
import re
from collections import defaultdict
def bits(expr):
    for part in expr.strip('{}').split(','):
        name=part.strip()
        m=re.fullmatch(r'(.*)\[(\d+):(\d+)\]',name)
        if m:
            for n in range(int(m[2]),int(m[3])-1,-1):
                yield f'{m[1]}[{n}]'
        else:
            yield name
def muxes(net,rows):
    drivers=defaultdict(set)
    for kind,name,risk,ports,params in rows:
        if risk=='direct':continue
        for output in re.findall(r'\.(?:DO|DOA|DOB)\(([^)]+)\)',ports):
            for bit in bits(output):
                if not re.match(r'^DO(_\d+)?\[',bit):drivers[bit].add(name)
    if not drivers:return set()
    flagged=set()
    # Cross hierarchy gives conservative candidates where local names repeat.
    for m in re.finditer(r'^  (LUT[34]|MUX2\S*)\s+\S+\s*\(\n([^;]+)\);(?:\ndefparam [^;]+?INIT=\d+\'h([0-9a-fA-F]+);)?',net,re.M):
        pins=dict(re.findall(r'\.(I\d|S\d)\(([^)]+)\)',m[2]))
        found={i:drivers[v.strip()] for i,v in pins.items() if v.strip() in drivers}
        if len(found)<2:continue
        if m[1].startswith('MUX'):
            pairs=[('I0','I1')]
        elif m[3]:
            # With other inputs fixed, each data input must control a
            # different branch of a third (select) input, allowing inversion.
            lut=int(m[3],16)
            size=int(m[1][-1])
            pairs=[]
            for i in range(size):
                for j in range(i):
                    if 'I'+str(i) not in found or 'I'+str(j) not in found:continue
                    for s in set(range(size))-{i,j}:
                        for base in (0, ((1<<size)-1)^((1<<i)|(1<<j)|(1<<s))):
                            def nib(b):
                                return (lut>>b & 1)|((lut>>(b+(1<<i))&1)<<1)|((lut>>(b+(1<<j))&1)<<2)|((lut>>(b+(1<<i)+(1<<j))&1)<<3)
                            if nib(base) in (5,10) and nib(base+(1<<s)) in (3,12) or nib(base) in (3,12) and nib(base+(1<<s)) in (5,10):
                                pairs.append(('I'+str(i),'I'+str(j)))
        else:continue
        for a,b in pairs:
            for x in found.get(a,[]):
                for y in found.get(b,[]):
                    if x!=y:flagged.update([x,y])
    return flagged
