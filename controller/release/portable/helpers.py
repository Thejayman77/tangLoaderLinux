"""Rebuild guest launchers and check the bytes actually present in the TLX images."""
import gzip
from pathlib import Path
import subprocess as sp
import struct

from package import ROOT, WORK, require


def check_helpers(out, tmp, kit):
    recipes=out/'recipes'
    src=recipes/'kernel'
    for h in ['contents.h','sha.h']:
        (src/'net'/h).write_bytes((WORK/'net47'/h).read_bytes())
    # The pinned normal image predates the extra INSTALL-only guards.
    # need() prints __LINE__ on failure. Restore the CP55 diagnostics in
    # the normal-only source copy, without changing the new installer.
    init=(src/'root/init.c').read_text()
    for anchor,line in [('int main(void){',46),(' need(!mount(disk',55)]:
        require(init.count(anchor)==1,anchor)
        init=init.replace(anchor,f'#line {line}\n'+anchor)
    (src/'root/normal-init.c').write_text(init)
    (src/'net/normal-start.c').write_text((src/'net/start.c').read_text().replace(
        '../root/init.c','../root/normal-init.c'))
    compiler=WORK/'userland/bin/rv32-gcc'
    for name,source,flags in [('INSTALL','root/init.c',['-DINSTALL','-DSETUP_REBOOT']),
                              ('CHECK','check_init.c',['-DTL_MAINTENANCE']),
                              ('TLU55','net/normal-start.c',['-DTL_NET47']),
                              ('wifi','net/wifi47.c',[])]:
        exe=tmp/(name+'.elf')
        sp.run([compiler,'-s',*flags,src/source,'-o',exe],check=True,cwd=ROOT)
        binary=exe.read_bytes()
        if name=='wifi':
            require(binary==(WORK/'distro59/tree/usr/tlnet47/wifi').read_bytes(),name)
            continue
        data=kit.read('sd/ROMS/LINUX/'+name+'.TLX')
        size,dt=struct.unpack_from('<II',data,8)
        dtb=tmp/'chosen.dtb'
        dtb.write_bytes(data[20+size:20+size+dt])
        def addr(key):
            v=sp.check_output(['fdtget','-t','x',dtb,'/chosen','linux,initrd-'+key])
            return int(v,16)-0x40000000
        start,end=addr('start'),addr('end')
        require(0<start<end<=size,name+' initrd bounds')
        initrd=data[20+start:20+end]
        if name=='INSTALL':
            initrd=gzip.decompress(initrd)
        require(initrd.count(binary)==1,name+' init mismatched')
        if name=='CHECK':
            require(initrd.count((WORK/'rw38/e2fsck').read_bytes())==1,'checker binary')
        else:
            local=(WORK/'distro59'/('INSTALL.cpio' if name=='INSTALL' else 'TLRW.cpio')).read_bytes()
            if name=='INSTALL':
                local=gzip.decompress(local)
            require(initrd.count(b'/dev/tlcard\0')==1 and
                    initrd.replace(b'/dev/tlcard\0',b'/dev/vda'+bytes(4))==local,
                    name+' QEMU payload mismatch')
    print('PASS three init binaries, e2fsck payload, QEMU initrd equivalence and wifi')
