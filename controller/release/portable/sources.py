"""Offline guest source inventory for the portable test kit. Never publish automatically."""
import difflib
import hashlib
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess as sp
import sys
import tempfile
import zipfile

from package import HERE, ROOT, WORK, require
from helpers import check_helpers

LITE = WORK/'linux-on-litex-vexriscv'
TLS = Path(os.environ.get('IDF_PATH',Path.home()/'.espressif/v6.0.2/esp-idf'))/'components/mbedtls/mbedtls'
TLS_REV = '6cc42afad309e861f4c07e6f106e2ab14a9cb8e5'
KFILES = ['drivers/tty/serial/liteuart.c','block/bdev.c','block/Makefile','fs/fat/inode.c','fs/fat/fat.h']


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def copy(src, dest):
    dest.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(src,dest)


def sources(out):
    archives = out/'upstream'
    for rule, archive, name in [
        ('kernel/fetch.sh','kernel/linux-6.12.tar.xz','linux-6.12.tar.xz'),
        ('kernel/checker_build.sh','rw38/src.tar.xz','e2fsprogs-1.47.2.tar.xz'),
        *(('userland/build.sh','userland/src/'+n,n) for n in
          ['musl-1.2.5.tar.gz','busybox-1.37.0.tar.bz2','nano-8.4.tar.xz','ncurses-6.5.tar.gz'])]:
        digest=sha(WORK/archive)
        require(any(digest in line and Path(archive).name in line for line in (ROOT/rule).read_text().splitlines()),name)
        copy(WORK/archive,archives/name)
    require(sp.check_output(['git','rev-parse','HEAD'],cwd=TLS,text=True).strip()==TLS_REV,'unexpected Mbed TLS')
    require(not sp.check_output(['git','status','--porcelain'],cwd=TLS),'modified Mbed TLS')
    sp.run(['git','archive','--format=tar.gz','--prefix=mbedtls/','-o',
            archives/('mbedtls-'+TLS_REV+'.tar.gz'),TLS_REV],cwd=TLS,check=True)
    for source in ['userland/src/nano-8.4/COPYING','userland/src/musl-1.2.5/COPYRIGHT',
                   'userland/src/ncurses-6.5/COPYING','userland/src/busybox-1.37.0/LICENSE',
                   'rw38/e2fsprogs-1.47.2/NOTICE','rw38/e2fsprogs-1.47.2/lib/uuid/COPYING']:
        copy(WORK/source,out/'notices'/source)
    for file in ['LICENSE','tf-psa-crypto/LICENSE']:
        copy(TLS/file,out/'notices/mbedtls'/file)
    sp.run(['tar','-xf', archives/'linux-6.12.tar.xz','-C',out/'notices',
            'linux-6.12/COPYING','linux-6.12/LICENSES',*['linux-6.12/'+k for k in KFILES]],check=True)
    for path in sp.check_output(['git','ls-files','kernel','userland','tools/bundle.py'],cwd=ROOT,text=True).splitlines():
        copy(ROOT/path,out/'recipes'/path)
    copy(WORK/'distro59/busybox-1.37.0/.config',out/'configs/busybox.config')
    copy(HERE/'sources.md',out/'README.md')
    for name in ['helpers.py','sources.py','checker.sh','userland.sh','rebuild.py','package.py','pins.c']:
        copy(HERE/name,out/'recipes/controller/release/portable'/name)
    bb=WORK/'distro59/busybox-1.37.0/include/autoconf.h'
    stamp=next(line for line in bb.read_text().splitlines() if line.startswith('#define AUTOCONF_TIMESTAMP '))
    (out/'configs/busybox.time').write_text(stamp+'\n')


def kernel_changes(out, tmp):
    clean=tmp/'clean'
    for k in KFILES:
        f=out/'notices/linux-6.12'/k
        copy(f,clean/k)
        f.unlink()
    uart, = (LITE/'buildroot/patches/linux/6.12').glob('0021*.patch')
    copy(uart,out/'recipes'/uart.name)
    build=(ROOT/'kernel/build-guest.sh').read_text()
    for name,driver,config in [('normal','usb55','usb55/result'),('check','rw40','rw40/result'),
                               ('install','rw35','rw39/nano')]:
        copy(WORK/config/'.config',out/'configs'/(name+'.config'))
        tree=tmp/name
        shutil.copytree(clean,tree)
        sp.run(['patch','-s','-p1','-i',uart],cwd=tree,check=True)
        with (tree/'block/bdev.c').open('a') as f:
            f.write(build.split("cat >>block/bdev.c <<'EOF'\n")[1].split('\nEOF')[0]+'\n')
        with (tree/'block/Makefile').open('a') as f:
            f.write('obj-y += tlcard.o\n')
        copy(WORK/driver/'result/block/tlcard.c',tree/'block/tlcard.c')
        if name=='normal':
            copy(ROOT/'kernel/net/tl51.c',tree/'block/tlnet.c')
            copy(ROOT/'kernel/net/tlusb.c',tree/'block/tlusb.c')
            changes=[]
            for i in (53,54,55):
                script=(ROOT/f'kernel/usb{i}.py').read_text()
                script=re.sub(r"^exec\(open\('/kernel/usb\d+.py'\).read\(\)\)$",'',script,flags=re.M)
                changes.append(script)
            sp.run([sys.executable,'-c','\n'.join(changes)],cwd=tree,check=True)
        patch=out/(name+'.patch')
        with patch.open('w') as dst:
            for p in sorted(tree.rglob('*')):
                if not p.is_file(): continue
                rel=p.relative_to(tree).as_posix()
                original=clean/rel
                old=original.read_text().splitlines(True) if original.exists() else []
                dst.writelines(difflib.unified_diff(old,p.read_text().splitlines(True),
                               'a/'+rel if old else '/dev/null','b/'+rel))
        verify=tmp/('verify-'+name)
        shutil.copytree(clean,verify)
        sp.run(['patch','-s','-p1','-i',patch],cwd=verify,check=True)
        for p in tree.rglob('*'):
            if p.is_file():require(sha(p)==sha(verify/p.relative_to(tree)),str(p))
        print('PASS kernel patch replay',name)


def verify_inputs(out, kit, tmp):
    report=[]
    # Preserve the exact CA input and board reference, independently of the
    # three final device trees decoded below.
    ca=Path('/opt/homebrew/etc/ca-certificates/cert.pem')
    require(sha(ca)=='82ffe3337f5917b3c0bbd7fb6f6616476457e11b7f9f7efc5e5c1dc4f6144587','CA input changed')
    copy(ca,out/'inputs/cert.pem')
    for name in ('reference.sha256','setup.sh'):
        copy(ROOT/'tools'/name,out/'recipes/tools'/name)
    refs=(ROOT/'tools/reference.sha256').read_text().splitlines()
    for name in ('opensbi.bin.tangnano20k','sipeed_tang_nano_20k.dtb'):
        require(sha(WORK/name)+'  '+name in refs,'reference changed '+name)
    dts=WORK/'sipeed_tang_nano_20k.dts'
    sp.run(['dtc','-q','-I','dts','-O','dtb','-o',tmp/'board.dtb',dts],check=True)
    require(sha(tmp/'board.dtb')==sha(WORK/'sipeed_tang_nano_20k.dtb'),'board DTS')
    copy(dts,out/'inputs'/dts.name)
    for mode,file,k in [('normal','TLU55','usb55/result/arch/riscv/boot/Image'),
                        ('check','CHECK','rw40/result/arch/riscv/boot/Image'),
                        ('install','INSTALL','rw39/nano/Image')]:
        data=kit.read('sd/ROMS/LINUX/'+file+'.TLX')
        size,dt,sbi=struct.unpack_from('<III',data,8)
        image=(WORK/k).read_bytes()
        require(len(image)<=size and image==data[20:20+len(image)],mode+' kernel mismatch')
        require(data[-sbi:]==(WORK/'opensbi.bin.tangnano20k').read_bytes(),mode+' OpenSBI mismatch')
        sp.run(['dtc','-q','-q','-I','dtb','-O','dts','-o',out/'configs'/(mode+'.dts')],
               input=data[20+size:20+size+dt],check=True)
        # The built-in cpio archive was generated before the final link.
        # Record both times. The kit also contains a separate boot initrd.
        pos=image.index(b'070701000002D1')
        epoch=int(image[pos+46:pos+54],16)
        (out/'configs'/(mode+'.epoch')).write_text(str(epoch)+'\n')
        stamp=re.search(rb'Linux version 6\.12\.0 [^\n]+ #1 ([^\n]+ UTC 2026)',image)
        (out/'configs'/(mode+'.time')).write_bytes(stamp[1]+b'\n')
        report.extend([f'{hashlib.sha256(data).hexdigest()}  {file}.TLX',f'{sha(WORK/k)}  {mode}/Image'])
    report.append(sha(WORK/'opensbi.bin.tangnano20k')+'  opensbi.bin.tangnano20k')
    roots=WORK/'distro59/tree/usr/tlnet47/roots'
    sp.run([sys.executable,ROOT/'userland/tls/roots.py',out/'inputs/cert.pem',
            tmp/'roots'],check=True)
    require(sha(tmp/'roots')==sha(roots),'local CA store differs from installed source')
    for p in sorted((WORK/'distro59/tree').rglob('*')):
        if p.is_file() and not p.is_symlink():
            report.append(f"{sha(p)}  root/{p.relative_to(WORK/'distro59/tree')}")
    (out/'ARTIFACTS.sha256').write_text('\n'.join(report)+'\n')


def export(stage):
    with tempfile.TemporaryDirectory(dir=stage) as folder:
        tmp=Path(folder)
        out=tmp/'sources'
        sources(out)
        kernel_changes(out,tmp)
        with zipfile.ZipFile(stage/'linux-rc67-test.zip') as kit:
            verify_inputs(out,kit,tmp)
            check_helpers(out,tmp,kit)
        entries=[p for p in sorted(out.rglob('*')) if p.is_file()]
        manifest=''.join(f'{sha(p)}  {p.relative_to(out)}\n' for p in entries)
        dest=stage/'guest-source-review.zip'
        with zipfile.ZipFile(tmp/'sources.zip','w') as archive:
            for p in entries:
                archive.write(p,p.relative_to(out),zipfile.ZIP_STORED if p.parent.name=='upstream' else zipfile.ZIP_DEFLATED)
            archive.writestr('SHA256SUMS',manifest)
        with zipfile.ZipFile(tmp/'sources.zip') as archive:
            require(archive.testzip() is None,'source archive readback')
        (tmp/'sources.zip').replace(dest)
        print('PASS source archive',len(entries),'files',dest)


if __name__=='__main__':
    export(Path(sys.argv[1]).resolve())
