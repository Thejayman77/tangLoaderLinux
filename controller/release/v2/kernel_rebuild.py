"""Rebuild exported guest kernels in one disposable Alpine VM and compare.

Usage: python3 -B controller/release/v2/kernel_rebuild.py EXPORT [target ...]

EXPORT is a folder written by kernel.py (TARGET.patch, TARGET.config,
TARGET.time, TARGET.epoch, TARGET.Image.sha256). Targets default to normal.
Fetches Alpine build tools over the network inside the VM. No physical
device is passed to the VM.
"""
from pathlib import Path
import hashlib, os, shutil, subprocess as sp, sys, tempfile

ROOT=Path(__file__).resolve().parents[3]
WORK=ROOT/'.work'
export=Path(sys.argv[1]).resolve()
targets=sys.argv[2:] or ['normal']
vm=WORK/'kernel'
e2=Path(os.getenv('E2FSPROGS',WORK/'native/e2fsprogs/1.47.4'))
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
guest="""#!/bin/sh
set -eu
cd /
apk add build-base clang19 llvm19 lld flex bison perl bc openssl-dev xz python3 e2fsprogs patch >/tools.log || { tail /tools.log; exit 1; }
mkdir /build
test "$(cat /sys/block/vda/serial)" = linux-scratch
mount -t ext4 /dev/vda /build
cd /build
tar xf /dev/vdb
sha256sum -c SHA256SUMS
export ARCH=riscv LLVM=1
for target in TARGETS; do
    echo "Building $target"
    tar xJf linux-6.12.tar.xz
    cd linux-6.12
    patch -s -p1 < ../$target.patch
    cp ../$target.config .config
    # Original builds recorded different times for built-in initramfs
    # and final link. Leave the first, temporary UTS_VERSION empty.
    sed -i "s|build-timestamp-auto = .*|build-timestamp-auto = $(cat ../$target.time)|" init/Makefile
    sed -i "s|^timestamp=$|timestamp='-t $(cat ../$target.epoch)'|" usr/gen_initramfs.sh
    make -j2 olddefconfig Image >../$target.log 2>&1 || { tail -25 ../$target.log; exit 1; }
    cmp .config ../$target.config || echo "Config changed $target"
    cp arch/riscv/boot/Image ../$target.Image
    cd ..
    sha256sum $target.Image
    rm -rf linux-6.12
done
sha256sum -c expected
sync
echo KERNEL_COMPARE_PASS
"""

with tempfile.TemporaryDirectory() as scratch:
    d=Path(scratch)
    inputs=d/'in'
    inputs.mkdir()
    (inputs/'rebuild.sh').write_text(guest.replace('TARGETS',' '.join(targets)))
    shutil.copyfile(WORK/'kernel/linux-6.12.tar.xz',inputs/'linux-6.12.tar.xz')
    expected=[]
    for t in targets:
        for ext in ('patch','config','time','epoch'):
            data=(export/f'{t}.{ext}').read_bytes()
            (inputs/f'{t}.{ext}').write_bytes(data.rstrip(b'\n') if ext in ('time','epoch') else data)
        expected.append((export/f'{t}.Image.sha256').read_text().replace(f'{t}.Image',f'{t}.Image'))
    (inputs/'expected').write_text(''.join(expected))
    (inputs/'SHA256SUMS').write_text(''.join(sha(f)+'  '+f.name+'\n' for f in sorted(inputs.iterdir())))
    sp.run(['tar','--format','ustar','-cf',d/'in.raw','.'],cwd=inputs,check=True,env=dict(os.environ,COPYFILE_DISABLE='1'))
    with (d/'work.img').open('xb') as f:
        f.truncate(4<<30)
    sp.run([e2/'sbin/mke2fs','-q','-t','ext4','-F',d/'work.img'],check=True,
           env=dict(os.environ,DYLD_LIBRARY_PATH=str(e2/'lib')+':/opt/homebrew/opt/gettext/lib'))
    script=r"""
set timeout 1500
spawn qemu-system-aarch64 -machine virt,accel=hvf -cpu host -m 1536 -smp 2 -nographic -no-reboot -kernel vmlinuz-virt -initrd vm.gz -append {console=ttyAMA0 rdinit=/custom quiet rootfstype=ramfs} -netdev user,id=net -device virtio-net-device,netdev=net -drive file=in.raw,format=raw,readonly=on,if=none,id=in -device virtio-blk-device,drive=in -drive file=work.img,format=raw,if=none,id=out -device virtio-blk-device,drive=out,serial=linux-scratch
expect {
    -re {(/|~) # } {send "cd /; tar xf /dev/vdb ./rebuild.sh && sh /rebuild.sh\r"}
    eof {exit 1}
    timeout {exit 2}
}
set result 1
expect {
    -re {KERNEL_COMPARE_PASS[\r\n]} {set result 0}
    -re {(/|~) # $} {}
    timeout {exit 2}
    eof {exit 1}
}
send "poweroff -f\r"
set timeout 20
expect eof
exit $result
"""
    # Match the signed Alpine kernel and its modules even when the package
    # mirror has advanced beyond the cached netboot kernel. Bootstrap only
    # into a scratch file. No physical device is passed to either VM.
    with (d/'boot.raw').open('xb') as f:
        f.truncate(256<<20)
    bootstrap = script.replace('file=work.img','file=boot.raw').replace('vmlinuz-virt',str(vm/'vmlinuz-virt')).replace('vm.gz',str(vm/'vm.gz'))
    bootstrap = bootstrap.replace('cd /; tar xf /dev/vdb ./rebuild.sh && sh /rebuild.sh',
        r'cd / && apk add --no-cache linux-virt && test \$(cat /sys/block/vda/serial) = linux-scratch && tar cf /dev/vda boot/vmlinuz-virt lib/modules && sync && echo BOOT_\x27\x27READY')
    bootstrap = bootstrap.replace('KERNEL_COMPARE_PASS','BOOT_READY')
    sp.run(['expect','-c',bootstrap],cwd=d,check=True)
    sp.run(['tar','xf','boot.raw','boot/vmlinuz-virt','lib/modules'],cwd=d,check=True)
    (d/'vmlinuz-virt').symlink_to('boot/vmlinuz-virt')
    shutil.copyfile(vm/'vm.gz',d/'vm.gz')
    with (d/'vm.gz').open('ab') as f:
        sp.run(['bash','-eo','pipefail','-c','find lib/modules | cpio -o -H newc | gzip -1'],
               cwd=d,stdout=f,check=True)
    (d/'custom').write_text((ROOT/'kernel/init').read_text().replace('virtio_net;', 'virtio_net ext4;'))
    (d/'custom').chmod(0o755)
    with (d/'vm.gz').open('ab') as f:
        sp.run(['bash','-eo','pipefail','-c','echo custom | cpio -o -H newc | gzip -1'],
               cwd=d,stdout=f,check=True)
    sp.run(['expect','-c',script],cwd=d,check=True)
