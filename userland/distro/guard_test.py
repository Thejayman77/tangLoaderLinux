"""Give PID 1 a valid gzip/newc archive with a truncated block stream."""
from pathlib import Path
import gzip, os, select, subprocess as sp, tempfile

os.chdir('.work/distro59')
data=bytearray(gzip.decompress(Path('INSTALL.cpio').read_bytes()))
start=0
while True:
    assert data[start:start+6]==b'070701'
    size=int(data[start+54:start+62],16)
    namesize=int(data[start+94:start+102],16)
    name=data[start+110:start+109+namesize]
    end=((start+110+namesize+3)&~3)+size
    if name==b'blocks':break
    start=(end+3)&~3
assert data[end:end+6]==b'070701'
# Keep every ID intact. Only the last block's payload loses four bytes.
data[start+54:start+62]=b'%08x'%(size-4)
del data[end-4:end]
with tempfile.TemporaryDirectory(dir='.') as temp:
    init=Path(temp)/'short.gz'
    init.write_bytes(gzip.compress(data,mtime=0))
    dest=Path(temp)/'blank.img'
    with dest.open('xb') as f:f.truncate(16<<30)
    args=['qemu-system-riscv32','-M','virt','-m','16M','-smp','1','-nographic','-monitor','none',
          '-no-reboot','-kernel','../rw39/virt/Image','-append',
          f'console=ttyS0 mem=8M rootfstype=ramfs initrd=0x80900000,{init.stat().st_size}',
          '-drive',f'if=none,id=drive0,format=raw,file={dest}',
          '-device','virtio-blk-device,drive=drive0','-device',f'loader,file={init},addr=0x80900000,force-raw=on']
    with sp.Popen(args,stdout=sp.PIPE,stderr=sp.STDOUT) as p:
        log=b''
        try:
            while select.select([p.stdout],[],[],10)[0]:
                b=os.read(p.stdout.fileno(),4096)
                if not b:break
                log+=b
                if b'SD startup stopped at' in log:break
        finally:p.terminate()
    assert b'SD startup stopped at' in log and b'unpacking failed' not in log,log[-400:]
    assert b'Installing Linux' not in log and dest.stat().st_blocks==0
    print('PASS incomplete last block rejected, zero disk blocks allocated')
