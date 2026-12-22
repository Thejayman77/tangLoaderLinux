"""Exercise the archived shell in a temporary copy, without executing guest binaries."""
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from build import HERE, sha, BASE, TARGET, OUT, FILES, APPS, inventory, upgrade


def run(work):
    root = work / 'root'
    shutil.copytree(BASE, root, symlinks=True)
    with zipfile.ZipFile(OUT / 'linux-v2-upgrade-internal.zip') as z:
        for name, data in upgrade().items():
            assert z.read(name) == data
        z.extractall(work)
    usb = work / 'LILV2'
    script = usb / 'UPDATE.SH'
    journal = root / 'usr/.lil-v2'
    local = journal / 'update.sh'
    data = script.read_text()
    assert data.count('\ncd /\n') == 1
    data = data.replace('\ncd /\n', '\ncd "$TESTROOT"\nsync() { :; }\n')
    mounts = root / 'proc/mounts'
    mounts.write_text('/dev/root / ext4 rw 0 0\n')
    data = data.replace(' /proc/mounts ', ' proc/mounts ')
    script.write_text(data)
    def call(action, fail=False, path=script, reply=''):
        p = subprocess.run(['/bin/sh', path, action], env={'TESTROOT':str(root)},
                           text=True, capture_output=True, cwd=work, input=reply)
        assert (p.returncode != 0) == fail, (action, p.stdout, p.stderr)
        return p.stdout
    sentinel = root / 'root/Downloads/game.sav'
    sentinel.write_bytes(b'personal data')
    original = inventory(root)
    call('check')
    assert inventory(root) == original
    apps = root / APPS
    apps.mkdir()
    call('apply', True)
    apps.rmdir()
    apps.symlink_to('missing')
    call('apply', True)
    apps.unlink()
    link = root/'usr/bin/wifi'
    target = link.readlink()
    link.unlink()
    link.symlink_to('foreign')
    call('apply', True)
    link.unlink()
    link.symlink_to(target)
    session = root / FILES[0]
    session.write_text('custom')
    call('apply', True)
    assert session.read_text() == 'custom'
    shutil.copy2(BASE / FILES[0], session)
    tar = usb / 'V2.TGZ'
    payload = tar.read_bytes()
    tar.write_bytes(payload[:-1])
    call('apply', True)
    tar.write_bytes(payload)
    script.write_text(data.replace('free=$(df', 'free=0 # $(df'))
    call('apply', True)
    assert inventory(root) == original
    print('PASS check, existing apps, dangling link, changed dependency, local edit, truncated media, low space')
    for line in ['mv "$j/new/$apps" "$apps"', 'changes install_session']:
        script.write_text(data.replace('\n    '+line+'\n', '\n    exit 42\n    '+line+'\n'))
        call('apply', True)
        assert 'Interrupted' in call('status', True, local)
        call('rollback', path=local)
        shutil.rmtree(journal)
        assert inventory(root) == original
    print('PASS recovery before publishing apps and before switching session')
    script.write_text(data)
    call('apply')
    assert 'installed' in call('status')
    call('apply', True)
    call('discard', True, local, 'DISCARD\n')
    expected = inventory(TARGET)
    expected['bin/session'] = ('0o755', sha((HERE.parent/'session').read_bytes()))
    expected['proc/mounts'] = original['proc/mounts']
    actual = inventory(root)
    assert {k:v for k,v in actual.items() if not k.startswith('usr/.lil-v2')
            and k not in (APPS+'/.upgrade99','root/Downloads/game.sav')} == expected
    print('PASS full target tree including all executable modes and links')
    pair = apps / 'lil/pair'
    pair.mkdir()
    (pair/'mac').write_text('private')
    guide = root / FILES[1]
    guide.write_text('post-install edit')
    current = inventory(root)
    call('rollback', True, local)
    assert inventory(root) == current
    shutil.copy2(TARGET / FILES[1], guide)
    usb.rename(work/'offline')
    call('rollback', path=local)
    call('rollback', path=local)
    assert 'restored' in call('status', path=local)
    assert (journal/'retired/lil/pair/mac').read_text() == 'private'
    assert {k:v for k,v in inventory(root).items() if not k.startswith('usr/.lil-v2')} == original
    call('discard', True, local, 'no\n')
    mounts.write_text('dev /usr/.lil-v2/retired tmpfs rw 0 0\n')
    call('discard', True, local, 'DISCARD\n')
    mounts.write_text('/dev/root / ext4 rw 0 0\n')
    assert (journal/'retired/lil/pair/mac').read_text() == 'private'
    call('discard', path=local, reply='DISCARD\n')
    assert inventory(root) == original
    (work/'offline').rename(usb)
    call('apply')
    # Capture exec instead of starting an interactive host shell.
    probe = session.read_text().replace('exec /bin/sh -i', 'echo "$PATH base-shell"; exit 0')
    probe = probe.replace('/usr/tl59',str(apps)).replace('/usr/.lil-v2',str(journal))
    probe = probe.replace('cd /root','cd /').replace('stty rows 32 cols 128',':')
    probe = probe.replace('if mkdir ', 'if /bin/mkdir ').replace('/dev/.launch80',str(work/'launch-flag'))
    launcher = apps/'lil/launch80'
    launcher.write_text('#!/bin/sh\necho launched\n')
    normal = subprocess.check_output(['/bin/sh','-c',probe],text=True)
    assert 'launched' in normal and 'rollback' not in normal
    (work/'launch-flag').rmdir()
    launcher.write_text('#!/bin/sh\nexit 1\n')
    failed = subprocess.check_output(['/bin/sh','-c',probe],text=True)
    assert 'rollback' in failed
    apps.rename(work/'disconnected')
    output = subprocess.check_output(['/bin/sh','-c',probe],text=True)
    assert 'rollback' in output and '/sbin:/usr/sbin:/bin:/usr/bin base-shell' in output
    call('rollback', path=local)
    call('discard', True, local, 'DISCARD\n')
    assert inventory(root)['bin/session'] == original['bin/session']
    print('PASS discard guards, re-upgrade, base shell and recovery with missing apps')
    print('PASS post-install edit refused, offline rollback twice, pairing and save preserved')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as folder:
        run(Path(folder))
