"""Build the V2 installer with its sparse image resident exactly once."""
from pathlib import Path
import subprocess as sp, zlib, tempfile, sys
sys.path.insert(0,'tools')
from bundle import bundle

def standalone(d,blocks,used):
    with tempfile.TemporaryDirectory() as temp:
        t=Path(temp)
        (t/'blocks').write_bytes(blocks)
        (t/'data.S').write_text('.section .payload,"a"\n.incbin "'+str(t/'blocks')+'"\n')
        sp.run(['.work/userland/bin/rv32-gcc','-nostdlib','-ffreestanding','-Wall','-Werror',
                '-DBLOCK_CRC='+hex(zlib.crc32(blocks))+'u','-Wl,--no-relax,-T,kernel/root/install.ld',
                'kernel/root/install.c',t/'data.S','-o',t/'elf'],check=True)
        objcopy=sp.check_output(['.work/userland/bin/rv32-gcc','-print-prog-name=objcopy'],text=True).strip()
        sp.run([objcopy,'-O','binary',t/'elf',t/'Image'],check=True)
        image=(t/'Image').read_bytes()
        assert image.endswith(blocks) and len(image)<=0x770000
        dt=t/'probe.dtb'
        dt.write_bytes(Path('.work/cardwrite/probe.dtb').read_bytes())
        for key in ['linux,initrd-start','linux,initrd-end','bootargs']:
            sp.run(['fdtput','-d',dt,'/chosen',key],check=True)
        b=bundle(image,dt.read_bytes(),Path('.work/cardwrite/opensbi.bin.tangnano20k').read_bytes())
        # Exercise the writer with a disposable file. Check every allocated
        # block against mke2fs independently of the installer's own readback.
        sp.run(['cc','-O2','-Wall','-Werror','kernel/root/install_test.c','-o',t/'test'],check=True)
        sp.run([t/'test',t/'blocks',t/'disk'],check=True)
        with (d/'root.ext4').open('rb') as src, (t/'disk').open('rb') as dst:
            for block in used:
                src.seek(block*4096)
                dst.seek(block*4096)
                if src.read(4096)!=dst.read(4096):
                    raise ValueError(f'installed block {block} differs')
        print('PASS installed blocks match root.ext4')
        (d/'INSTALL.TLX').write_bytes(b)
