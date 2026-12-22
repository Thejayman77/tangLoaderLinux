"""Stage the console tools for CP55 without replacing the running init."""
from pathlib import Path
import tarfile,io,hashlib
d=Path('.work/distro59')
with tarfile.open(d/'tools.tgz','w:gz',format=tarfile.USTAR_FORMAT) as t:
    def add(name,data):
        f=tarfile.TarInfo(name)
        f.mode=0o755
        f.size=len(data)
        t.addfile(f,io.BytesIO(data))
    for item in (d/'busybox-1.37.0/busybox.links').read_text().splitlines():
        if item.startswith('/sbin/') and item!='/sbin/ifconfig':continue
        f=tarfile.TarInfo(Path(item).name)
        f.type=tarfile.SYMTYPE
        f.linkname='busybox'
        f.mode=0o755
        t.addfile(f)
    add('fast50',(d/'fast50').read_bytes())
    add('fetch',Path('userland/fetch').read_bytes().replace(b'/usr/tlnet47/',b'/usr/tl59/'))
    add('guide',Path('userland/distro/guide').read_bytes())
    add('usb',Path('userland/distro/usb').read_bytes().replace(b'#!/bin/sh',b'#!/usr/tl59/sh'))
    session=Path('userland/distro/session').read_bytes().replace(b'PATH=/sbin',b'PATH=/usr/tl59:/sbin').replace(b'exec /bin/sh -i',b'exec /usr/tl59/sh -i')
    add('session',session)
for name in ('busybox','tools.tgz'):
    data=(d/name).read_bytes()
    print(name,len(data),hashlib.sha256(data).hexdigest())
