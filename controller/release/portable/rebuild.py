"""Replay the guest kernel sources in one disposable Alpine VM on the build Mac."""
from pathlib import Path
import os, re, shutil, subprocess as sp, sys, tempfile, zipfile
from package import ROOT, WORK, require
from sources import sha

stage=Path(sys.argv[1]).resolve()
vm=WORK/'kernel'
e2=Path(os.getenv('E2FSPROGS',WORK/'native/e2fsprogs/1.47.4'))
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
for target in install check normal; do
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
with tempfile.TemporaryDirectory(dir=stage) as scratch:
    d=Path(scratch)
    inputs=d/'in'
    inputs.mkdir()
    (inputs/'rebuild.sh').write_text(guest)
    with zipfile.ZipFile(stage/'guest-source-review.zip') as z:
        for name in z.namelist():
            if name.endswith(('.patch','.config','linux-6.12.tar.xz')) and name.startswith(('upstream/','configs/','normal.','install.','check.')):
                (inputs/Path(name).name).write_bytes(z.read(name))
    expected=[]
    with zipfile.ZipFile(stage/'linux-rc67-test.zip') as kit:
        for target,tlx,k in [('normal','TLU55','usb55/result/arch/riscv/boot/Image'),
                             ('check','CHECK','rw40/result/arch/riscv/boot/Image'),
                             ('install','INSTALL','rw39/nano/Image')]:
            image=(WORK/k).read_bytes()
            require(kit.read('sd/ROMS/LINUX/'+tlx+'.TLX')[20:20+len(image)]==image,target)
            stamp=re.search(rb'Linux version 6\.12\.0 [^\n]+ #1 ([^\n]+ UTC 2026)',image)
            require(re.fullmatch(rb'[A-Za-z0-9 :]+', stamp[1]),target+' timestamp')
            (inputs/(target+'.time')).write_bytes(stamp[1])
            pos=image.index(b'070701000002D1')
            epoch=int(image[pos+46:pos+54],16)
            (inputs/(target+'.epoch')).write_text(str(epoch))
            expected.append(sha(WORK/k)+'  '+target+'.Image\n')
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
