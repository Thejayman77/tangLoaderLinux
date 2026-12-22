"""Compare the exact bundle, UART alignment and first formatter call after Initmem."""
from pathlib import Path
import struct,sys
root=Path(__file__).resolve().parents[1]
tlx=(root/'.work/first-boot/linux.tlx').read_bytes()
n=struct.unpack_from('<I',tlx,8)[0]
kernel=tlx[20:20+n]
assert kernel[0x108ad0:0x108ad4]==bytes.fromhex('83 47 09 00')
data=(root/'evidence/boot3/rtl.log').read_bytes()
data=data[data.index(b'Loaded. '):]
marker=b'[    0.000000] SBI specification'
offset=data.index(marker)
assert offset==1566 and data[:offset].endswith(b'0x00000000407fffff]\r\n')
events=[dict(x.split('=') for x in line.split()[1:]) for line in Path(sys.argv[1]).read_text().splitlines() if line.startswith('TRACE n=1566 ')]
def event(pc):
    return next(x for x in events if x['pc']==pc)
arg=event('c0026d14')['a0']
assert event('c0026d14')['ra']=='c0113dd4'
assert arg==event('c00283ec')['a3']==event('c0026adc')['s8']==event('c0108a64')['a2']==event('c0108ad0')['s2']
index=int(arg,16)-0xc0000000
assert kernel[index:].startswith(b'\x016SBI specification v%lu.%lu detected\n\0')
lookup=event('c0108ad0')
assert lookup['ra']=='c0026aec'
print('Next message offset',offset,'row/column (zero based)',divmod(offset,128))
print('Format pointer',arg,repr(kernel[index:].split(b'\0')[0]))
for key,panel in [('sp',0xc01a9e40),('a0',0xc01a9e9c),('a3',0xc01a9f44)]:
    val=int(lookup[key],16)
    print(f'{key} simulation {val:08x} photo {panel:08x} difference {panel-val:+d}')
    assert panel-val==32
print('PASS photo opcode and reference call correlation')
