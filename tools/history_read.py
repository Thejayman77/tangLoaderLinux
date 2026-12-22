"""Read frozen pages through the locked diagnostic. Decode in retirement order."""
from pathlib import Path
import sys,struct
from sweep import peek,poke

def capture(request,out):
    def meta():return int.from_bytes(peek(request,0xc88,4),'little')
    status=meta()
    print('history status %08x'%status,flush=True)
    if status>>18!=0x2d03:raise ValueError('expected full frozen history')
    pages=[]
    try:
        for page in range(256):
            expected=(status&~255)|page
            for _ in range(3):
                poke(request,0xc80,page)
                block=peek(request,0xc40,64)
                if all(x[3]==expected for x in struct.iter_unpack('<4I',block)):break
            else:raise ValueError((page,block.hex()))
            pages.extend(f'{z:08x}{y:08x}{x:08x}' for x,y,z,m in struct.iter_unpack('<4I',block))
            if page%64==63:print('pages',page+1,flush=True)
    finally:poke(request,0xc81,0)
    out.write_text('%03x\n'%((status>>8)&1023)+'\n'.join(pages)+'\n')

def decode(path):
    lines=path.read_text().splitlines()
    p=int(lines.pop(0),16)
    assert p<1024 and len(lines)==1024
    for i,row in enumerate(lines[p:]+lines[:p]):
        val,insn,pc=struct.unpack('>III',bytes.fromhex(row))
        if pc&2:
            detail=f'trap privilege={(insn>>4)&3} cause={insn&15} interrupt={insn>>31} tval={val:08x}'
        else:
            detail=f'{insn:08x} '+(f'x{(insn>>7)&31:02d}={val:08x}' if pc&1 else '-')
        print(f'{i:04d} {pc&~3:08x} {detail}')
    assert pc&2 and insn==0x1d
if __name__=='__main__':decode(Path(sys.argv[1]))
