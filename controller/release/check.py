"""Check an isolated V2 integration tree and the installation identity reader."""
from pathlib import Path
import re, struct, subprocess, sys, tempfile, zlib

stage = Path(sys.argv[1]).resolve()
main = stage / 'main'
forbidden = (b'/api/dev49', b'/api/tlro', b'dev_console', b'dev_secret',
             b'dev_key.h', b'h_native_refs', b'dev.inc')
def check(path):
    data = path.read_bytes()
    for name in forbidden:
        # esp_vfs_dev_console_register is ESP-IDF's local serial console.
        found = (re.search(rb'(?<![a-zA-Z0-9_])dev_console(?![a-zA-Z0-9_])', data)
                 if name == b'dev_console' else name in data)
        if found or path.name.encode() == name:
            raise ValueError(f'{path}: contains {name!r}')

for path in main.rglob('*'):
    if path.is_file():
        check(path)
if '--binary' in sys.argv:
    image = stage / 'build/tangloader.bin'
    check(image)
    check(image.with_suffix('.elf'))
    key = Path('.work/console49/dev.key')
    if key.exists() and key.read_bytes() in image.read_bytes():
        raise ValueError('development key present')
    if 'linux_provision(pins)' not in (main/'linux_upgrade.h').read_text():
        for name,offset in [('unit1.cid',0), ('root.ext4',1128)]:
            source = Path('.work/root41')/name
            if source.exists():
                with source.open('rb') as f:
                    f.seek(offset)
                    pin = f.read(16)
                if len(pin)!=16 or pin in image.read_bytes() or pin in image.with_suffix('.elf').read_bytes():
                    raise ValueError('private identity in ordinary build or invalid reference')
    print('PASS firmware and ELF console exclusion')

with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    src = tmp / 'id.c'
    src.write_text('''#define LINUX_ID_PATH "id"
#include "linux_identity.h"
int main(void) {
    uint8_t cid[16], uuid[16];
    if (!linux_identity(cid, uuid)) return 1;
    for (int i=0;i<16;i++)
        if (cid[i]!=i || uuid[i]!=i+16) return 2;
    return 0;
}
''')
    subprocess.run(['cc','-std=c11','-Wall','-Werror','-I',main,src,'-o',tmp/'check'],check=True)
    def verify(data, expected=1):
        if data is not None:
            (tmp/'id').write_bytes(data)
        if subprocess.run(['./check'],cwd=tmp).returncode != expected:
            raise ValueError('unexpected identity result')
    def seal(data):
        return data + struct.pack('<I',zlib.crc32(data))
    body = b'TLID' + struct.pack('<I',1) + bytes(range(32))
    good = seal(body)
    verify(None)
    verify(good,0)
    verify(good+b'x')
    verify(seal(b'BAD!'+body[4:]))
    verify(seal(body[:4]+struct.pack('<I',2)+body[8:]))
    for offset in (8,24):
        for fill in (0,255):
            verify(seal(body[:offset]+bytes([fill])*16+body[offset+16:]))
    for i in range(len(good)):
        verify(good[:i])
        verify(good[:i]+bytes([good[i]^1])+good[i+1:])
print('PASS controller source exclusion and 97 installation record checks')

private = 'linux_provision(pins)' in (main/'linux_upgrade.h').read_text()
with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    test = Path(__file__).with_name('migration.c').resolve()
    flags = ['-DMIGRATE'] if private else []
    subprocess.run(['cc','-std=gnu11','-Wall','-Werror','-fsanitize=address,undefined',
                    *flags,'-I',main,test,'-o',tmp/'migration'],check=True)
    subprocess.run(['./migration'],cwd=tmp,check=True)
    if private:
        # Verify the actual startup migration against the original root and card.
        with Path('.work/root41/root.ext4').open('rb') as f:
            f.seek(1128)
            uuid = f.read(16)
        cid = Path('.work/root41/unit1.cid').read_bytes()
        expected = seal(b'TLID'+struct.pack('<I',1)+cid+uuid)
        if (tmp/'migrated').read_bytes()!=expected:
            raise ValueError('migration differs from installed identity')
