"""Collect one internal review set only after checking all four archives."""
import hashlib
from hashlib import sha256
from pathlib import Path, PurePosixPath
import shutil, sys, tempfile, zipfile
from package import require, kit, WORK

stage=Path(sys.argv[1]).resolve()
dest=Path(sys.argv[2]).resolve()
require(not dest.exists(),'choose an unused output directory')
require(stage.parent==WORK and stage.name.startswith('stage61.'),'expected a release stage')
expected=kit(stage)
names=['linux-rc67-test.zip','controller-source.zip','guest-source-review.zip','gateware-review.zip']
def read_manifest(raw):
    result={}
    for line in raw.decode().splitlines():
        digest,name=line.split('  ',1)
        require(name not in result,'duplicate hash '+name)
        result[name]=digest
    return result
with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
    out=Path(temp)/'linux-rc67'
    out.mkdir()
    sums=[]
    for name in names:
        path=out/name
        shutil.copyfile(stage/name,path)
        with zipfile.ZipFile(path) as z:
            files=[entry for entry in z.namelist() if not entry.endswith('/')]
            hashes=read_manifest(z.read('SHA256SUMS'))
            require(sorted(files)==sorted([*hashes,'SHA256SUMS']),name+' inventory')
            for entry,h in hashes.items():
                require('..' not in PurePosixPath(entry).parts and not entry.startswith('/'),entry)
                with z.open(entry) as stream:
                    require(hashlib.file_digest(stream,'sha256').hexdigest()==h,entry)
            if name==names[0]:
                require(set(files)==set(expected) and all(z.read(f)==expected[f] for f in files),'kit mismatch')
            elif name==names[1]:
                for f in files:
                    if f.startswith('tangloader/main/'):
                        require(z.read(f)==(stage/f.split('/',1)[1]).read_bytes(),f)
            elif name==names[2]:
                artifacts=read_manifest(z.read('ARTIFACTS.sha256'))
                for f,data in expected.items():
                    if f.endswith('.TLX'):
                        require(artifacts[Path(f).name]==sha256(data).hexdigest(),f)
        sums.append(sha256(path.read_bytes()).hexdigest()+'  '+name)
        print('PASS',name,len(files),'files')
    (out/'SHA256SUMS').write_text('\n'.join(sums)+'\n')
    out.rename(dest)
