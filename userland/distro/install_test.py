"""Exercise the installer and normal boot on a new, disposable sparse image."""
from pathlib import Path
import hashlib
import os
import select
import subprocess as sp
import tempfile
import time
import sys

project = Path.cwd()
stage = os.environ.get('TL_SETUP_TEST')
os.chdir('.work/distro59')


# Compare installed files inside the running guest with the packaging inputs.
# Keep the UART command short enough to fit the simulated console input.
checks = {('/'+f.relative_to('tree').as_posix()).encode(): hashlib.sha256(f.read_bytes()).hexdigest().encode()
          for f in sorted(Path('tree').rglob('*')) if not f.is_symlink() and f.is_file()}
required = b'/bin/session /bin/nano /bin/busybox /usr/bin/guide /usr/bin/fetch /usr/bin/usb /usr/tlnet47/roots /usr/tlnet47/fast50 /usr/tlnet47/wifi'.split()
assert all(path in checks for path in required)


def boot(disk, install, refuse=False, interrupt=False, write=False):
    init = Path('INSTALL.cpio' if install else 'TLRW.cpio')
    kernel = '../rw39/virt/Image' if install else '../virt47/result/arch/riscv/boot/Image'
    args = 'console=ttyS0 earlycon=uart8250,mmio,0x10000000 mem=8M '
    if install:
        args += 'rootfstype=ramfs '
    args += f'initrd=0x80900000,{init.stat().st_size}'
    cmd = ['qemu-system-riscv32', '-M', 'virt', '-m', '16M', '-smp', '1',
           '-nographic', '-monitor', 'none', '-no-reboot', '-kernel', kernel,
           '-append', args, '-drive', f'if=none,id=drive0,format=raw,file={disk}',
           '-device', 'virtio-blk-device,drive=drive0',
           '-device', f'loader,file={init},addr=0x80900000,force-raw=on']
    with sp.Popen(cmd, stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.STDOUT) as p:
        try:
            log = b''
            sent = False
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline and select.select([p.stdout], [], [], 25)[0]:
                data = os.read(p.stdout.fileno(), 4096)
                if not data:
                    break
                print(data.decode(errors='replace'), end='', flush=True)
                log += data
                assert b'unpacking failed' not in log and b'panic' not in log
                assert b'SD startup stopped at' not in log
                if interrupt and b'Installing Linux on SD  128/' in log:
                    p.kill()
                    return
                if b'Existing filesystem. Installation refused.' in log:
                    assert refuse and b'Installing Linux' not in log
                    return
                if not sent and b'tangUX' in log and b'# ' in log.split(b'tangUX')[-1]:
                    assert not install and not refuse
                    sent = True
                    prefix = b'echo persistent > /root/result; ' if write else b''
                    p.stdin.write(prefix + b'cat /root/result; '
                                  b'for f in /bin/* /usr/bin/* /usr/tlnet47/* /etc/* '
                                  b'/etc/init.d/* /usr/share/terminfo/*/*; '
                                  b'do [ -f "$f" ] && [ ! -L "$f" ] && sha256sum "$f"; '
                                  b'done; guide; sync; reboot -f\n')
                    p.stdin.flush()
                if b'Restarting system' in log or b'Power down' in log:
                    break
            if install:
                assert not interrupt and not refuse and not sent
                assert b'Installation complete. Restarting Linux.' in log
                assert b'Restarting system' in log and b'Starting init from ext4' not in log
                return
            assert not refuse and sent and b'\npersistent' in log
            assert b'tangUX   |   Local console' in log and b'Restarting system' in log
            for name, digest in checks.items():
                assert digest + b'  ' + name + b'\n' in log.replace(b'\r',b''), name
            print(f'PASS {len(checks)} installed files match the root tree')
        finally:
            p.terminate()


with tempfile.TemporaryDirectory(dir='.') as temp:
    disk = Path(temp)/'install.img'
    with disk.open('xb') as f:
        f.truncate(16 << 30)
    boot(disk, True, interrupt=True)
    with disk.open('rb') as f:
        assert not any(f.read(4096))
    boot(disk, True)
    with disk.open('rb') as f:
        header = f.read(4096)
    assert header[1080:1082] == b'\x53\xef'
    with Path('root.ext4').open('rb') as f:
        f.seek(1128)
        assert header[1128:1144] == f.read(16) != bytes(16)
    if stage:
        # Exercise pending/swap decisions with the actual guest-written
        # superblock and simulated card IDs before either normal boot.
        tests = ('portable/test.py',) if (Path(stage)/'main/portable.h').exists() else ('setup/test.py', 'setup/tv.py')
        for test in tests:
            sp.run([sys.executable, 'controller/release/'+test, stage, disk.resolve()],
                   cwd=project,check=True)
    # Simulate a torn final block after writing the ext4 magic but
    # before writing the second half of the superblock. No user boot yet.
    with disk.open('r+b') as f:
        f.seek(1536)
        f.write(bytes(2560))
    boot(disk, True)
    with disk.open('rb') as f:
        assert header == f.read(4096)
    boot(disk, False, write=True)
    before = disk.stat().st_mtime_ns
    boot(disk, True, refuse=True)
    assert disk.stat().st_mtime_ns == before
    boot(disk, False)
    print('PASS interrupted install, blank and torn retries, normal boot, UUID, reinstall refused without writes, persistent file and guide')
