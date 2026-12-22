"""Rehearse the kit on a sparse file. Never takes a drive path."""
from pathlib import Path
import struct
import subprocess as sp
import sys
import tempfile
import zipfile

src = Path(__file__).resolve().parent
stage = Path(sys.argv[1]).resolve()
main = stage/'main'
start = 8192
length = 8 * 2097152
offset = start * 512
with tempfile.TemporaryDirectory(dir=stage) as scratch:
    tmp = Path(scratch)
    def run(*args):
        sp.run(args, cwd=tmp, check=True)
    v2 = len(sys.argv)>2
    package = Path(sys.argv[2]) if v2 else stage/'linux-rc67-test.zip'
    with zipfile.ZipFile(package) as kit:
        expected = {'INSTALL.TLX','TLU77.TLX' if v2 else 'TLU55.TLX','CHECK.TLX'}
        if {Path(k).name for k in kit.namelist() if k.startswith('sd/ROMS/LINUX/')} != expected:
            raise ValueError('Unexpected Linux bundle set')
        payload = {k[3:]:kit.read(k) for k in kit.namelist() if k.startswith('sd/') and not k.endswith('/')}
    if v2:
        prior = {
            'ROMS/INFO/DOS.TSV':b'TLDOS1\n',
            'ROMS/NES/SAVES/OLD.SAV':bytes(range(256))*32,
            'ROMS/NES/STATES/OLD.SA':b'prior state',
            'FDAUTO.BAT':b'@ECHO OFF\r\n',
            'ROMS/ARCADE/TLU55.TLX':b'previous bundle',
        }
        if set(prior) & set(payload): raise ValueError('Kit overwrites user data')
        payload = {**prior, **payload}
    disk = tmp/'card.img'
    with disk.open('xb') as f:
        mbr = bytearray(512)
        mbr[440:444] = b'TEST'
        mbr[450] = 12
        struct.pack_into('<II',mbr,454,start,length)
        mbr[510:512] = b'\x55\xaa'
        f.write(mbr)
        f.truncate(offset+length*512)
    image = 'card.img@@'+str(offset)
    run('mformat','-i',image,'-F','-c','64','-H',str(start),'-v','TANGTEST','::')
    with disk.open('r+b') as f:
        f.truncate(32 << 30)
    made=set()
    for name,data in payload.items():
        dest=Path(name)
        if dest.is_absolute() or '..' in dest.parts: raise ValueError(name)
        for folder in reversed(dest.parents):
            if folder != Path('.') and folder not in made:
                run('mmd','-i',image,'::'+str(folder))
                made.add(folder)
        (tmp/'source').write_bytes(data)
        run('mcopy','-i',image,'source','::'+name)
    print('Temporary FAT32 image allocated',disk.stat().st_blocks*512,'bytes')
    run('cc','-std=gnu11','-Wall','-Werror','-fsanitize=address,undefined','-I',main,
        src/'card_test.c',main/'metadata.c',main/'sdplan.c',main/'table_recovery.c','-o','test')
    run('./test')
    for name,data in payload.items():
        run('mcopy','-i',image,'::'+name,'readback')
        if data != (tmp/'readback').read_bytes():
            raise ValueError(name+' changed')
        (tmp/'readback').unlink()
    print('PASS FAT32 file readback,',len(payload),'files')
