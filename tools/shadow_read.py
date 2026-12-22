"""Retrieve frozen event pages and annotate the saved frame path."""
from pathlib import Path
import sys,struct
from sweep import peek,poke

def capture(request,out):
    status=int.from_bytes(peek(request,0xc8c,4),'little')
    print(f'watch status {status:08x}',flush=True)
    if status>>24!=0xd3 or not status&(1<<18):raise ValueError('not frozen')
    ptr=(status>>9)&511
    pages=[]
    try:
        for p in range(512 if status&(1<<19) else ptr):
            if p%256==0:poke(request,0xc81,16+(p>>8))
            for _ in range(3):
                poke(request,0xc80,p&255)
                block=peek(request,0xc00,64)
                if int.from_bytes(block[-4:],'little')==(status&~511)|p:break
            else:raise ValueError((p,block.hex()))
            pages.append(block[:52][::-1].hex())
            if p%128==127:print('watch pages',p+1,flush=True)
    finally:poke(request,0xc81,0)
    out.write_text('\n'.join(pages[ptr:]+pages[:ptr])+'\n')

def decode(lines):
    for i,line in enumerate(lines):
        pc,eff,pa,store,di,shadow,raw,b,bd,ba,ea,f,index=struct.unpack('>13I',bytes.fromhex(line))[::-1]
        wa,prev=index&1023,index>>10
        tag=f'{i:04} pc={pc:08x}'
        if f>>21&1 and ea>>2&1023==1021:
            print(tag,f'EX addr={ea:08x} wr={f>>22&1} fire={f>>23&1} rs2={f>>24:02x}')
        if f>>16&1 and prev==1021:
            print(tag,f'RAW idx={prev:03x} data={raw:08x} shadow={shadow:08x}')
        if f>>18&1 and (eff>>2&1023==1021 or pc==0x407c0708):
            print(tag,f'WB addr={eff:08x} phys={pa:08x} wr={f>>19&1} fire={f>>20&1} mask={f>>4&15:x} store={store:08x} hit={f>>17&1} B={b:08x} shadow={shadow:08x}')
        if f>>13&1 and (wa==1021 or (f>>12&1 and wa>>4==63)):
            print(tag,f'L1 idx={wa:03x} fill={f>>12&1} be={f&15:x} di={di:08x} prior={shadow:08x}')
        if f>>15&1 and ba>>6==0x101f73f:
            print(tag,f'BUS addr={ba:08x} wr={f>>14&1} sel={f>>8&15:x} data={bd:08x}')

if __name__=='__main__':decode(Path(sys.argv[1]).read_text().splitlines())
