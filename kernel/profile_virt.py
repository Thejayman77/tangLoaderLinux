"""Compare two sparse SD fixtures using RV32 virtio. Guest writes are temporary."""
from pathlib import Path
import subprocess as sp
import sys
root=Path('.work/rw39').resolve()
def run(case,init):
    (root/'init.cpio').write_bytes(init)
    disk={'empty':'blank.ext4','pop':'pop/pop.ext4'}[case]
    assert (root/disk).is_file()
    cmd=['qemu-system-riscv32','-M','virt','-m','16M','-smp','1','-nographic','-monitor','none','-no-reboot','-kernel','virt/Image','-append','console=ttyS0 earlycon=uart8250,mmio,0x10000000 mem=8M initrd=0x80900000,'+str(len(init)),'-drive','if=none,id=drive0,format=raw,snapshot=on,file='+disk,'-device','virtio-blk-device,drive=drive0','-device','loader,file=init.cpio,addr=0x80900000,force-raw=on']
    cmd+=['-trace','enable=virtio_blk_handle_read','-trace','enable=virtio_blk_handle_write']
    with sp.Popen(cmd,cwd=root,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.STDOUT) as p:
        try:
            for raw in p.stdout:
                print(raw.decode(errors='replace').rstrip(),flush=True)
                if b'CHECK_OK' in raw:break
                if b'panic' in raw or b'CHECK_FAILED' in raw:sys.exit(1)
            else:sys.exit(2)
        finally:p.terminate()

if __name__=='__main__':
    init=bytearray(Path('.work/rw38/Image').read_bytes()[0x300000:])
    # A hard link or extra userspace tools aren't needed. Patch only the literal device path.
    assert init.count(b'/dev/tlcard\0')==1
    init=init.replace(b'/dev/tlcard\0',b'/dev/vda'+bytes(4))
    run(sys.argv[1],init)
