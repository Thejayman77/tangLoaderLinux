"""Build an offline upgrade from two pinned, clean guest trees."""
import gzip
import hashlib
import io
from pathlib import Path
import shlex
import stat
import tarfile
import zipfile

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[3] / '.work'
BASE = WORK / 'distro59/tree'
TARGET = WORK / 'distro92/tree'
OUT = WORK / 'release99'
APPS = 'usr/tl59'
FILES = ['bin/session', 'usr/bin/guide', 'usr/bin/usb',
         'usr/share/terminfo/74/tl128', 'usr/share/terminfo/t/tl128']


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inventory(root):
    result = {}
    for p in sorted(root.rglob('*')):
        name = p.relative_to(root).as_posix()
        if p.is_symlink():
            result[name] = ('link', str(p.readlink()))
        elif p.is_file():
            result[name] = (oct(stat.S_IMODE(p.stat().st_mode)), sha(p.read_bytes()))
        elif p.is_dir():
            result[name] = ('dir', '-')
        else:
            raise ValueError(name)
    return result


def upgrade():
    old, new = inventory(BASE), inventory(TARGET)
    for tree, key in [(old, '59'), (new, '92')]:
        if sha(repr(tree).encode()) != (HERE / ('tree' + key + '.sha256')).read_text().strip():
            raise ValueError('Review changed distro' + key + ' inputs')
    session = (HERE.parent/'session').read_bytes()
    new['bin/session'] = ('0o755', sha(session))
    added = sorted(new.keys() - old.keys())
    if (old.keys() - new.keys() or {n for n in old if old[n] != new[n]} != set(FILES)
            or any(n != APPS and not n.startswith(APPS + '/') for n in added)):
        raise ValueError('Unexpected upgrade scope')
    raw = io.BytesIO()
    links, checks = [], []
    with tarfile.open(fileobj=raw, mode='w', format=tarfile.USTAR_FORMAT) as archive:
        for name in FILES + added:
            kind, value = new[name]
            if kind == 'link':
                links.append('ln -s ' + shlex.quote(value) + ' ' + shlex.quote(name))
            elif kind != 'dir':
                data = session if name == 'bin/session' else (TARGET / name).read_bytes()
                entry = tarfile.TarInfo(name)
                entry.mode, entry.size = int(kind, 8), len(data)
                archive.addfile(entry, io.BytesIO(data))
                checks.append(f'{value}  {name}')
    payload = gzip.compress(raw.getvalue(), mtime=0)
    script = (HERE / 'update.sh').read_text()
    for token, lines in {
        'SHA': [sha(payload)],
        'DIRECTORIES': [n for n in old if old[n][0] == 'dir' and n.startswith(('bin','usr','etc','sbin'))],
        'DEPENDENCIES': [f'{n} {old[n][1]}' for n in
                         ('bin/sh', 'init', 'sbin/init', 'sbin/getty', 'usr/bin/https',
                          'usr/bin/wifi', 'usr/tlnet47/busybox', 'usr/tlnet47/https')],
        'EXECUTABLES': [n for n, (mode, _) in old.items() if mode == '0o755'],
        'BASE': [f'{v}  {n}' for n, (k, v) in old.items() if k not in ('link','dir')],
        'CHANGES': [f'{n} {old[n][1]} {new[n][1]}' for n in FILES],
        'CHECKS': checks,
        'LINKS': links,
        'APPDIRS': ['mkdir -p ' + n for n in added if new[n][0] == 'dir'],
    }.items():
        script = script.replace('@' + token + '@', '\n'.join(lines))
    return {'LILV2/UPDATE.SH': script.encode(), 'LILV2/V2.TGZ': payload}


def bundle(name, files):
    OUT.mkdir(exist_ok=True)
    path = OUT / name
    with zipfile.ZipFile(path, 'w') as z:
        for key, data in sorted(files.items()):
            z.writestr(zipfile.ZipInfo(key), data)
    return sha(path.read_bytes()) + '  ' + name + '\n'


def pairing():
    folder = HERE.parent / 'pair'
    files = {key: (folder/key).read_bytes() for key in ('pair.py','board.sh','README.txt')}
    userland = WORK.parent / 'userland'
    relay = (userland/'apps/relay.py').read_text()
    relay = (relay[:relay.index('unit = ')] +
             """home = Path(os.environ['LIL_PAIR_HOME'])
mac, unit = (home/'addresses').read_text().splitlines()

""" + relay[relay.index('def public('):])
    host = (userland/'desk89/host.py').read_text()
    host = host[:host.index('sys.path.insert')] + host[host.index('from relay import'):]
    host = host.replace("root=Path.home()/'lil-share'", "root=home/'files'")
    if "root=home/'files'" not in host or '192.168.' in relay:
        raise ValueError('Review paired host settings')
    for name, src in [('relay.py',relay), ('host.py',host)]:
        files[name] = src.replace('Unit 1','device').encode()
    return files


if __name__ == '__main__':
    files = upgrade()
    files['README.txt'] = (HERE / 'README.txt').read_bytes()
    sums = bundle('linux-v2-upgrade-internal.zip', files)
    sums += bundle('linux-v2-pair-internal.zip', pairing())
    (OUT / 'SHA256SUMS').write_text(sums)
