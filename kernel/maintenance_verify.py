from pathlib import Path
import os,struct,zlib,hashlib,re,tempfile,subprocess as sp
base=Path('.work/rw40').resolve()
e2=Path(os.getenv('E2FSPROGS',base.parent/'native/e2fsprogs/1.47.4'))
os.environ['DYLD_LIBRARY_PATH']=str(e2/'lib')+':/opt/homebrew/opt/gettext/lib'
bundle=(base/'CHECK.TLX').read_bytes()
assert bundle[4:8]==b'TLX1' and zlib.crc32(bundle[4:])==int.from_bytes(bundle[:4],'little')
assert hashlib.sha256(bundle).hexdigest()=='2cfa2deec8a289eb5964e4e2803f54ba912d92fd41cac22695240e522d395bb5'
pos=20
for name,length in zip(['Image','probe.dtb','opensbi.bin.tangnano20k'],struct.unpack_from('<III',bundle,8)):
    data=(base/'normal'/name).read_bytes()
    assert bundle[pos:pos+length]==data.ljust(length,b'\0')
    pos+=length
assert len(bundle)==pos
for mode in ['normal','force']:
    d=base/mode
    stats=(d/'boot.stats').read_text()
    reports=[int(v) for v in re.findall(r'mailbox (\d+)',stats)]
    assert reports[0]==256 and reports[-1]==1792 and len(reports)==len(set(reports))
    assert all((v>>8)<=6 and (v&255)<=100 for v in reports[:-1])
    if mode=='force':assert set(v>>8 for v in reports)==set(range(1,8))
    assert stats.index('mailbox 1792')<stats.index('control 8 value 101')<stats.index('released at')
    print(mode,'mailbox changes',len(reports),'PASS result before release')
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        disk=Path(tmp)/'overlay.ext4'
        src=(d/'blank.ext4').resolve()
        assert src.is_file() and src.is_relative_to(base.parent) and src.stat().st_size==16*1024**3
        sp.run(['cp','-c',src,disk],check=True)
        updates=(d/'updates').read_bytes()
        assert updates and len(updates)%520==0
        with disk.open('r+b') as f:
            for n in range(0,len(updates),520):
                off=int.from_bytes(updates[n:n+8],'little')
                assert off%512==0 and off<16*1024**3
                f.seek(off);f.write(updates[n+8:n+520])
        assert b'needs_recovery' not in sp.check_output([e2/'sbin/dumpe2fs','-h',disk])
        print(sp.check_output([e2/'sbin/e2fsck','-fn',disk]).decode().splitlines()[-1])
        if mode=='normal':
            assert sp.check_output([e2/'sbin/debugfs','-R','cat /probe',disk])==b'A'*4096
            print('PASS committed transaction restored all 4096 bytes')
