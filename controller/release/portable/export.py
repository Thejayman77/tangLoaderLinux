"""Export a standalone S3 build and a base-bound integration diff for internal review."""
from pathlib import Path
import shutil, subprocess as sp, sys, tempfile, zipfile
from hashlib import sha256
from package import require, ROOT

stage=Path(sys.argv[1]).resolve()
version=sys.argv[2] if len(sys.argv)>2 else 'linux-rc67'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from loader_source import BASES, PROFILE, compare, export, materialize
profile={'linux-rc67':'rc67','linux-rc97':'rc97','linux-rc101':'cp101','v2-rc1':'v2','v2-rc2':'v2','v2-rc3':'v2','v2-rc4':'v2','v2-pad3':'v2','v2-card':'v2','v2-setup':'v2','v2-keys':'v2','v2-usb':'v2','v2-reinstall':'v2','tangloader-v2.0.0':'v2'}[version]
inputs=['CMakeLists.txt','sdkconfig.defaults','sdkconfig.defaults.esp32s3','partitions.csv']
def tree(src,dest):
    shutil.copytree(src/'main',dest/'main')
    for path in inputs:
        shutil.copyfile(src/path,dest/path)
    for p in (dest/'main').rglob('*'):
        if p.is_file():
            require(p.suffix in ('.h','.c','.inc','.js','.html') or
                    p.name in ('CMakeLists.txt','Kconfig.projbuild','idf_component.yml'),str(p))

def manifest(folder):
    return ''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p.relative_to(folder)}\n'
                   for p in sorted(folder.rglob('*')) if p.is_file() and '.git' not in p.parts)

def git(*args):
    return sp.check_output(['git',*args],cwd=work)

with tempfile.TemporaryDirectory(dir=stage) as name:
    tmp=Path(name)
    work=tmp/'patch'
    out=tmp/'controller'
    project=out/'tangloader'
    loader=tmp/'base'
    materialize(loader,profile,portable=False)
    tree(loader,work)
    if profile=='rc67':
        # Reproduce the legacy portable profile from its pinned base.
        import os
        log=sp.check_output(['bash',ROOT/'controller/release/stage.sh','--portable'],
                            cwd=ROOT,env=dict(os.environ,SOURCE_ONLY='1'),text=True)
        clean=Path(log.splitlines()[0])
        require(clean.parent==ROOT/'.work' and clean.name.startswith('stage61.'),'unexpected legacy output')
        try:
            compare(stage,clean)
            tree(clean,project)
        finally:
            shutil.rmtree(clean)
    else:
        clean=tmp/'profile'
        materialize(clean,profile)
        compare(stage,clean)
        tree(clean,project)
        (out/'PROFILE-HEAD').write_text(PROFILE+'\n')
    export(loader,BASES[profile],'LICENSE','LICENSING.txt','release/notices/S3.txt',
           'release/notices/Platform.md','release/notices/dependencies')
    git('init','-q')
    before=manifest(work)
    git('add','-f','.')
    original=git('write-tree').decode().strip()
    shutil.rmtree(work/'main')
    tree(project,work)
    git('add','-f','.')
    patch=git('diff','--binary','--cached',original)
    git('read-tree','--reset','-u',original)
    require(manifest(work)==before,'base restoration failed')
    if patch:  # V2 builds tangLoader as committed: the patch is empty.
        sp.run(['git','apply','--check','-'],cwd=work,input=patch,check=True)
        sp.run(['git','apply','-'],cwd=work,input=patch,check=True)
    require(manifest(work)==manifest(project),'patch replay differs')
    (out/'loader.patch').write_bytes(patch)
    (out/'BASE.sha256').write_text(before)
    (out/'BASE-HEAD').write_bytes((BASES[profile]+'\n').encode())
    shutil.copyfile(loader/'dependencies.lock',project/'dependencies.lock')
    for f in ('LICENSE','LICENSING.txt'):
        shutil.copyfile(loader/f,project/f)
    for f in ('S3.txt','Platform.md','dependencies'):
        source=loader/'release/notices'/f
        target=out/'notices'/f
        target.parent.mkdir(exist_ok=True)
        if source.is_dir(): shutil.copytree(source,target)
        else: shutil.copyfile(source,target)
    (out/'README.txt').write_text("""Internal S3 integration candidate. ESP-IDF 6.0.2, esp32s3 only.
In the supplied tangloader folder with the ESP-IDF environment active, run
idf.py -D IDF_TARGET=esp32s3 -D PROJECT_VER=@VERSION@ build
The component manager needs a cache or network access. No flash is required.
The release rehearsal limits concurrency to two compile jobs.

loader.patch is relative to the tangLoader commit in BASE-HEAD.
The portable V2 profile is pinned in PROFILE-HEAD. Use a disposable copy, compare
the complete input inventory and run git apply --check before integration.
Never apply it over an unrelated checkout. The standalone folder already
includes the Linux changes. The source notices are inherited from the
platform and require final distribution review.
""".replace("@VERSION@",version))
    (out/'SHA256SUMS').write_text(manifest(out))
    zipname=shutil.make_archive(str(tmp/'sources'),'zip',out)
    with zipfile.ZipFile(zipname) as z:
        require(z.testzip() is None,'source archive CRC')
    Path(zipname).replace(stage/'controller-source.zip')
    print('PASS exact V2 patch replay and controller source archive',original)
