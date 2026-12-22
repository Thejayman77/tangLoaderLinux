"""Verify a local internal V2 release pair against its source and guest fixture."""
from pathlib import Path
from hashlib import sha256
import subprocess as sp, sys, tempfile, zlib, struct
from preflight import require, archive, manifest, compare

if not __debug__:
    raise SystemExit('Run with assertions enabled')
portable=Path(__file__).resolve().parents[1]/'portable'
sys.path.insert(0,str(portable))
from package import proof

release=Path(sys.argv[1] if len(sys.argv)>1 else '.work/release97').resolve()
sums=manifest((release/'SHA256SUMS').read_bytes())
version=next(v for v in ('tangloader-v2.0.0','v2-reinstall','v2-usb','v2-keys','v2-setup','v2-card','v2-pad3','v2-rc4','v2-rc3','v2-rc2','v2-rc1','linux-rc101','linux-rc97') if v+'-internal.zip' in sums)
kit=version+'-internal.zip'
source='controller-source.zip'
require(set(sums)=={kit,source}, 'Expected the two release archives')
for name,digest in sums.items():
    require(sha256((release/name).read_bytes()).hexdigest()==digest,name)
files=archive(release/kit)
sources=archive(release/source)
fw=files['controller/tangloader.bin']
require(fw[48:80].rstrip(b'\0')==version.encode() and sha256(fw[:-32]).digest()==fw[-32:],'Firmware mismatch')
core=files['core/Linux.tlc']
_,length,crc=struct.unpack_from('<III',core)
bits=zlib.decompress(core[128:],-15)
require(len(bits)==length and zlib.crc32(bits)==crc,'Core mismatch')
names=['TLU77.TLX','CHECK.TLX','INSTALL.TLX']
images=[files['sd/ROMS/LINUX/'+n] for n in names]
require(all(sha256(b).digest() in fw for b in images),'Firmware image pins')
require(files['optional/TL91.COM'] in fw, 'DOS helper mismatch')
require(files['optional/HOOK.TXT']==b'IF EXIST C:\\TL91.REQ C:\\TL91.COM\r\n','DOS hook mismatch')
require(sources['tangloader/main/web/index.html'] in fw,'Web page differs from archive')
with tempfile.TemporaryDirectory() as scratch:
    tmp=Path(scratch)
    for name,data in sources.items():
        if name.startswith('tangloader/'):
            p=tmp/name
            p.parent.mkdir(exist_ok=True,parents=True)
            p.write_bytes(data)
    stage=tmp/'tangloader'
    main=stage/'main'
    def compile_test(name,*args,code=None):
        exe=tmp/name
        sp.run(['cc','-Wall','-Werror','-std=gnu11','-I',main,*args,'-o',exe],input=code,check=True)
        return exe
    pins=compile_test('pins',portable/'pins.c',main/'lease.c')
    paths=sp.check_output([pins],input=core[:128]+b''.join(map(proof,images))).decode().splitlines()
    require(paths==['0:/ROMS/LINUX/'+n for n in names],'Incorrect card paths')
    catalog=compile_test('catalog','-x','c','-',code=b'''
#include <stdio.h>
#include "catalog.h"
int main(void){
    char buf[4096]={0}; app_list apps;
    if(fread(buf,1,sizeof buf,stdin)>=sizeof buf || !parse_apps(buf,&apps))return 1;
    for(int i=1;i<apps.count;i++)puts(apps.entries[i].id);
}
''')
    ids=sp.check_output([catalog],input=files['sd/ROMS/INFO/APPS.TSV']).decode().splitlines()
    targets=Path('.work/v2root/tree/usr/tl59/lil/apps')
    require(len(ids)==14 and set(ids)=={p.name for p in targets.iterdir() if p.is_file()},'Guest apps differ')
    covers={'L'+x.upper() for x in ids}|{'LSHELL','DSHELL'}
    wanted={'sd/ROMS/INFO/'+x+'.ART' for x in covers}|{'sd/ROMS/INFO/APPS.TSV'}|{'sd/'+x[3:] for x in paths}
    require(wanted=={k for k in files if k.startswith('sd/')},'Unexpected SD payload')
    card=tmp/'compare'
    info=card/'roms/info'
    info.mkdir(parents=True)
    (info/'apps.tsv').write_bytes(b'custom catalog')
    (info/'LWEB.ART').write_bytes(files['sd/ROMS/INFO/LWEB.ART'])
    (info/'lirc.art').write_bytes(b'custom cover')
    (card/'roms/linux').symlink_to(info)
    result={path:status for status,path in compare(card,files)}
    require(result['ROMS/INFO/APPS.TSV']==result['ROMS/INFO/LIRC.ART']=='conflict' and
            result['ROMS/INFO/LWEB.ART']=='identical' and result['ROMS/INFO/LFM.ART']=='missing'
            and all(result[x[3:]]=='conflict' for x in paths),'File conflict detection')
    print('PASS archive pair, firmware pins, core, DOS helper, web UI, 14 apps, 16 covers and file conflicts',flush=True)
    installer=tmp/'INSTALL.TLX'
    installer.write_bytes(images[2])
    for script,args in [('platform_test.py',['TLU77.TLX']),('test.py',['.work/v2root/sb.fixture',installer]),('card_test.py',[release/kit])]:
        sp.run([sys.executable,portable/script,stage,*args],check=True)
