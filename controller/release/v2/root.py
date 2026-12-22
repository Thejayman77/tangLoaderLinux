"""Populate a new root from project inputs only. Never read a live home or pairing."""
from pathlib import Path
import gzip, hashlib, os, sys, subprocess
sys.path.insert(0,'userland/pkg')
from catalog import catalog
w=Path('.work')
u=Path('userland')
r=w/os.environ.get('TL_ROOT_BUILD','distro92')/'tree'
assert r.parent.name in ('distro92','v2root')
b=r/'usr/tl59'
l=b/'lil'
for folder in ('installed','apps','repo','examples'):
    (l/folder).mkdir(parents=True)
def put(p,data,mode=0o755):
    if isinstance(data,Path): data=data.read_bytes()
    assert not p.is_symlink() and not p.exists(),p
    p.write_bytes(data)
    p.chmod(mode)
def link(p,target):
    p.symlink_to(os.path.relpath(target,p.parent))
for item in (w/'distro59/busybox-1.37.0/busybox.links').read_text().splitlines():
    link(b/Path(item).name,r/item.lstrip('/'))
for name in ('wifi','https','usb','fetch'):
    link(b/name,r/'usr/bin'/name)
for name in ('roots','fast50'):
    link(b/name,r/'usr/tlnet47'/name)
put(b/'colors',u/'color79/colors')
put(l/'color-profile',u/'color79/profile',0o644)
put(l/'launch80',w/'apps82/launch')
(r/'bin/session').write_bytes(Path(__file__).with_name('session').read_bytes())
for name in ('hello','mandel','guess','start'):
    put(l/'examples'/f'{name}.lua',u/'lua'/f'{name}.lua',0o644)
for name,source in [('fm',w/'fm/fm'),('lua',w/'lua/lua'),('scp',w/'ssh/scp'),
                    ('dropbearmulti',w/'ssh/dropbearmulti'),('lab',u/'apps/lab')]:
    put(l/name,source)
for name in ('ssh','dbclient','dropbear','dropbearkey'):
    link(l/name,l/'dropbearmulti')
put(l/'ssh-start',(u/'apps/ssh-start').read_bytes().replace(b'export HOME=',b'''[ -s "$dir/mac" ] || { echo "Pair this unit before starting SSH."; exit 1; }
export HOME='''))
guide=b''.join((u/f/'guide').read_bytes() for f in ('distro','apps','pkg'))
put(l/'guide',guide+b"echo '  colors   Show palette. Use desk for apps. SSH hosting and share require pairing.'\n")
repo=catalog()
for name,data in repo.items():
    put(l/name,data,0o644 if name.startswith('repo/') else 0o755)
for p in l.iterdir():
    if p.is_file() and os.access(p,os.X_OK):link(b/p.name,p)
rows=(u/'desk89/apps.tsv').read_text().splitlines()[1:]
apps=[line.split('\t')[0] for line in rows]
for row in repo['repo/index'].decode().splitlines():
    name,kind,version,digest,_=row.split(' ',4)
    if kind=='optional':
        data=gzip.decompress(repo['repo/'+name+'.gz'])
        if name in apps:
            put(l/'installed'/name,data)
            link(b/name,l/'installed'/name)
    else: data=(b/name).read_bytes()
    assert hashlib.sha256(data).hexdigest()==digest,name
for name in apps:
    assert os.access(b/name,os.X_OK),name
    link(l/'apps'/name,b/name)
assert len(apps)==14 and not (l/'pair').exists()
for p in r.rglob('*'):
    if p.is_symlink():
        assert p.resolve().is_relative_to(r.resolve()) and (p.exists() or p.name in ('mtab','resolv.conf')),p
    elif p.is_file() and p.read_bytes().startswith(b'#!') and b'sh' in p.read_bytes().splitlines()[0]:
        subprocess.run(['sh','-n',p],check=True)
print('14 launcher targets, catalog digests, scripts and links passed')
