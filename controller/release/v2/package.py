"""Internal, offline, fresh-card S3 kit. Use only project assets."""
from pathlib import Path
import subprocess as sp, sys, zipfile, tempfile
from hashlib import sha256
src=Path(__file__).resolve().parent
tools=src.parent/'portable'
sys.path.insert(0,str(tools))
from package import proof,require
w=Path('.work')
import argparse
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('stage',type=Path)
parser.add_argument('out',type=Path)
parser.add_argument('--profile',choices=['rc97','cp101','v2'],default='v2')
args=parser.parse_args()
stage,out=args.stage.resolve(),args.out.resolve()
version={'rc97':'linux-rc97','cp101':'linux-rc101','v2':'tangloader-v2.0.0'}[args.profile]
out.mkdir(parents=True,exist_ok=False)
fw=(stage/'build/tangloader.bin').read_bytes()
require(fw[48:80].rstrip(b'\0')==version.encode() and fw[80:112].rstrip(b'\0')==b'tangloader'
    and sha256(fw[:-32]).digest()==fw[-32:],'firmware version or digest')
if args.profile=='v2':
    core=(w/'v2-direct/Linux.tlc').read_bytes()
    require(sha256(core).hexdigest()=='ffd91a60029f09ac381734087e3fd391c84e01e23b4cdfe9e24d40887325f578','Linux direct USB image')
else:
    core=(w/'color79/linux.tlc').read_bytes()
    require(sha256(core).hexdigest()=='12e260ff5afdb78ced49a70614931efbd2dd0f2170eb83cee4d6aa437aa525a4','CP79 image')
blobs=[(w/f).read_bytes() for f in ('usb78/TLU77.TLX','rw40/CHECK.TLX','v2root/INSTALL.TLX')]
proofs=list(map(proof,blobs))
with tempfile.TemporaryDirectory() as tmp:
    exe=Path(tmp)/'probe'
    sp.run(['cc','-Wall','-Werror','-std=gnu11','-I',stage/'main',tools/'pins.c',stage/'main/lease.c','-o',exe],check=True)
    paths=sp.check_output([exe],input=core[:128]+b''.join(proofs)).decode().splitlines()
    require(paths==['0:/ROMS/LINUX/'+f+'.TLX' for f in ('TLU77','CHECK','INSTALL')],'card layout')
    for i in range(3):
        bad=proofs.copy()
        bad[i]=bad[i][:-1]+bytes([bad[i][-1]^1])
        require(sp.run([exe],input=core[:128]+b''.join(bad),capture_output=True).returncode==2,'incorrect digest accepted')
readme=(src/'README.txt').read_bytes().replace(b'integration 97',b'integration '+version.split('-',1)[1].encode())
if args.profile=='rc97':
    readme=(readme[:readme.index(b'Optional DOS shortcuts')]
            + b'Optional DOS shortcut, tested on Unit 1 with F163 and FreeDOS\n'
            + readme[readme.index(b'  Use only an existing FreeDOS'):])
files={'controller/tangloader.bin':fw,'core/Linux.tlc':core,
       'README.txt':readme,
       'CARD-PREP.md':Path('CARD-PREP.md').read_bytes().replace(b'offline CP66',b'internal '+version.encode()),
       # The kit ships exactly the helper the firmware embeds and checks.
       'optional/TL91.COM':bytes(map(int,(stage/'main/dos_guest.h').read_text().split('guest[]={')[1].split('}')[0].split(','))),
       'optional/HOOK.TXT':b'IF EXIST C:\\TL91.REQ C:\\TL91.COM\r\n'}
files.update({'sd/'+k[3:]:data for k,data in zip(paths,blobs)})
info='sd/ROMS/INFO/'
index=Path('userland/desk89/apps.tsv').read_bytes()
files[info+'APPS.TSV']=index
names=['LSHELL']+['L'+line.split('\t')[0].upper() for line in index.decode().splitlines()[1:]]+['DSHELL']
for name in names:
    art=(w/('dos91' if name.startswith('D') else 'desk89')/'art'/(name+'.ART')).read_bytes()
    require(len(art)==65024 and art.startswith(b'TLART\0\x02') and max(art[512:])<64,name)
    files[info+name+'.ART']=art
def sums(items):
    return ''.join(f'{sha256(data).hexdigest()}  {name}\n' for name,data in sorted(items)).encode()
files['SHA256SUMS']=sums(files.items())
target=out/(version+'-internal.zip')
with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
    for name,data in sorted(files.items()):z.writestr(name,data)
with zipfile.ZipFile(target) as z:
    require(sorted(z.namelist())==sorted(files) and all(z.read(k)==v for k,v in files.items()),'ZIP mismatch')
sp.run([sys.executable,tools/'export.py',stage,version],check=True)
source=out/'controller-source.zip'
(stage/'controller-source.zip').replace(source)
with zipfile.ZipFile(source) as z:
    require(version.encode() in z.read('README.txt'),'wrong source instructions')
    for line in z.read('SHA256SUMS').decode().splitlines():
        digest,name=line.split('  ',1)
        require(sha256(z.read(name)).hexdigest()==digest,name)
(out/'SHA256SUMS').write_bytes(sums((p.name,p.read_bytes()) for p in (source,target)))
print('PASS firmware, core, three bundle pins, digest rejection, 16 covers and archive readback')
