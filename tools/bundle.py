"""Pack a simulation reference bundle. No production linker guarantees."""
from pathlib import Path
from struct import pack
from zlib import crc32

def bundle(kernel, dtb, sbi):
    kernel += bytes(-len(kernel)%4)
    dtb += bytes(-len(dtb)%4)
    sizes = tuple(map(len,(kernel,dtb,sbi)))
    if not all(0<n<=limit for n,limit in zip(sizes,(0x780000,0x40000,0x20000))):
        raise ValueError("payload outside fixed window")
    body=pack('<4sIII', b'TLX1', *sizes)+kernel+dtb+sbi
    return pack('<I',crc32(body))+body

if __name__=='__main__':
    parts = [Path(p).read_bytes() for p in ('../Image','probe.dtb','../opensbi.bin.tangnano20k')]
    Path('linux.tlx').write_bytes(bundle(*parts))
