"""Create a fresh root without reading the development unit."""
from pathlib import Path
import hashlib, os, shutil, subprocess

d=Path('.work/distro59')
source=Path('userland/distro')
out=Path('.work')/os.environ['TL_ROOT_BUILD'] if os.getenv('TL_ROOT_BUILD') in ('distro92','v2root') else d
root=out/'tree'
root.mkdir()
for name in 'bin sbin dev etc/init.d proc sys root/Downloads tmp mnt/usb usr/bin usr/sbin usr/tlnet47 usr/share/terminfo/t usr/share/terminfo/74'.split():
    (root/name).mkdir(parents=True,exist_ok=True)
(root/'tmp').chmod(0o1777)
(root/'root').chmod(0o700)
def copy(src,name,mode=0o755):
    p=root/name
    assert not p.exists() and not p.is_symlink()
    shutil.copyfile(src,p)
    p.chmod(mode)
def link(dst,target):
    p=root/dst
    p.symlink_to(os.path.relpath(root/target,p.parent))

copy(d/'busybox','bin/busybox')
for line in (d/'busybox-1.37.0/busybox.links').read_text().splitlines():
    link(line.lstrip('/'),'bin/busybox')
link('init','sbin/init')
link('etc/mtab','proc/self/mounts')
link('etc/resolv.conf','dev/resolv.conf')
for name in ['inittab','group','passwd','fstab','init.d/rcS']:
    copy(source/'etc'/name,'etc/'+name,0o755 if name.endswith('rcS') else 0o644)
copy(source/'session','bin/session')
copy('.work/userland/nano','bin/nano')
subprocess.run(['tic','-o',out/'ti','userland/tl128.ti'],check=True)
ti=next((out/'ti').glob('*/tl128'))
for prefix in ('t','74'):
    copy(ti,'usr/share/terminfo/'+prefix+'/tl128',0o644)
for cmd in ['guide','usb']:
    copy(source/cmd,'usr/bin/'+cmd)
copy('userland/fetch','usr/bin/fetch')
copy(d/'fast50','usr/tlnet47/fast50')
copy(d/'wifi','usr/tlnet47/wifi')
copy('.work/bridge50/roots','usr/tlnet47/roots',0o644)
link('usr/tlnet47/busybox','bin/busybox')
link('usr/tlnet47/https','usr/tlnet47/fast50')
for name in ['wifi','https']:
    link('usr/bin/'+name,'usr/tlnet47/'+name)
for p in sorted(root.rglob('*')):
    if p.is_symlink():
        assert p.resolve().is_relative_to(root.resolve())
        assert p.exists() or p.name in ('mtab','resolv.conf'),p
    elif p.is_file():
        print(hashlib.sha256(p.read_bytes()).hexdigest(),p.relative_to(root))
