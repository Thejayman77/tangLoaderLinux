"""Export the shipped TLU77 (normal boot) kernel as patch + config + times.

Usage: python3 -B controller/release/v2/kernel.py OUT

Replays CP77's committed edits on a clean Linux 6.12 tree, exactly as
kernel/build-guest.sh and kernel/usb77.sh did inside the build VM, checks the
driver files against the copies the CP77 build saved (.work/usb77/kbuild/block)
and writes OUT/normal.patch, normal.config, normal.time, normal.epoch,
the TLU77 init and DTB, and SHA256SUMS. kernel_rebuild.py then builds
the patch in a disposable Alpine VM and compares the Image byte for byte.
"""
import difflib, hashlib, re, shutil, struct, subprocess as sp, sys, tarfile, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORK = ROOT/'.work'
K = ROOT/'kernel'
BUILD = WORK/'usb77/kbuild'
TLX = WORK/'usb78/TLU77.TLX'
UART = next((WORK/'linux-on-litex-vexriscv/buildroot/patches/linux/6.12').glob('0021*.patch'))
BDEV = """
bool tl_writer_accounting(void);
bool tl_writer_accounting(void)
{
\treturn !bdev_allow_write_mounted;
}
"""


def fail(msg):
    sys.exit('FAIL ' + msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def chain():
    """usb53 -> usb54 -> usb55 -> usb71 -> usb77 as one script with paths made local."""
    parts = []
    for name in ('usb53', 'usb54', 'usb55', 'usb71', 'usb77'):
        s = (K/f'{name}.py').read_text()
        s = re.sub(r"^exec\(open\('/kernel/usb\d+\.py'\)\.read\(\)\)$", '', s, flags=re.M)
        parts.append(s.replace("'/kernel/", f"'{K}/"))
    return '\n'.join(parts)


def main(out):
    out = Path(out).resolve()
    if out.exists():
        fail(f'{out} exists')
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        with tarfile.open(WORK/'kernel/linux-6.12.tar.xz') as tar:
            tar.extractall(t, filter='data')
        clean = t/'linux-6.12'
        tree = t/'tree'
        shutil.copytree(clean, tree, symlinks=True)
        sp.run(['patch', '-s', '-p1', '-i', UART], cwd=tree, check=True)
        shutil.copyfile(K/'tlcard.c', tree/'block/tlcard.c')
        with (tree/'block/bdev.c').open('a') as f:
            f.write(BDEV)
        with (tree/'block/Makefile').open('a') as f:
            f.write('obj-y += tlcard.o\n')
        # kernel/usb77.sh, in order.
        shutil.copyfile(K/'net/tl51.c', tree/'block/tlnet.c')
        shutil.copyfile(K/'net/tlusb.c', tree/'block/tlusb.c')
        sp.run([sys.executable, '-c', chain()], cwd=tree, check=True)
        card = tree/'block/tlcard.c'
        s = card.read_text()
        s = re.sub(r'^(static int tlcard_probe)', r'#include "tlnet.c"\n\1', s, count=1, flags=re.M)
        s = s.replace('ra_pages = 2;\n', 'ra_pages = 2;\n        if (writable && !of_property_read_bool(pdev->dev.of_node, '
                      '"tangloader,maintenance")) tl_register_net();\n', 1)
        card.write_text(s)
        for name in ('tlcard.c', 'tlusb.c', 'tlnet.c', 'msc.inc'):
            if (tree/'block'/name).read_bytes() != (BUILD/'block'/name).read_bytes():
                fail(f'block/{name} differs from the CP77 build copy')
        changed = []
        with (out/'normal.patch').open('w') as dst:
            for p in sorted(tree.rglob('*')):
                if not p.is_file() or p.is_symlink() or p.name.endswith(('.orig', '.rej')):
                    continue  # patch(1) leftovers are not sources
                rel = p.relative_to(tree).as_posix()
                o = clean/rel
                if o.exists() and o.read_bytes() == p.read_bytes():
                    continue
                changed.append(rel)
                old = o.read_text().splitlines(True) if o.exists() else []
                dst.writelines(difflib.unified_diff(old, p.read_text().splitlines(True),
                               'a/' + rel if old else '/dev/null', 'b/' + rel))
        verify = t/'verify'
        shutil.copytree(clean, verify, symlinks=True)
        sp.run(['patch', '-s', '-p1', '-i', out/'normal.patch'], cwd=verify, check=True)
        for rel in changed:
            if (verify/rel).read_bytes() != (tree/rel).read_bytes():
                fail(f'patch replay differs: {rel}')
    shutil.copyfile(BUILD/'.config', out/'normal.config')
    image = (BUILD/'arch/riscv/boot/Image').read_bytes()
    tlx = TLX.read_bytes()
    size, dt, sbi = struct.unpack_from('<III', tlx, 8)
    if tlx[20:20 + len(image)] != image:
        fail('kbuild Image is not the TLU77 kernel')
    stamp = re.search(rb'Linux version 6\.12\.0 [^\n]+ #1 ([^\n]+ UTC 2026)', image)
    (out/'normal.time').write_bytes(stamp[1] + b'\n')
    pos = image.index(b'070701000002D1')
    (out/'normal.epoch').write_text(str(int(image[pos + 46:pos + 54], 16)) + '\n')
    (out/'normal.Image.sha256').write_text(sha(image) + '  normal.Image\n')
    (out/'TLU77.dtb').write_bytes(tlx[20 + size:20 + size + dt])
    shutil.copyfile(WORK/'usb77/init', out/'TLU77.init')
    files = sorted(p for p in out.iterdir() if p.is_file())
    (out/'SHA256SUMS').write_text(''.join(f'{sha(p.read_bytes())}  {p.name}\n' for p in files))
    print(f'PASS normal kernel patch: {len(changed)} files changed, driver copies match CP77')


if __name__ == '__main__':
    main(sys.argv[1])
