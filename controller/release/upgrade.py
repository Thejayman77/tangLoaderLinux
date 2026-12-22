"""Prepare a private CP58 migration build, using only archived trust anchors."""
import hashlib
from pathlib import Path
import sys

stage = Path(sys.argv[1]).resolve()
private = Path('.work').resolve()
if stage.parent != private or not stage.name.startswith('stage61.'):
    raise SystemExit('Use the isolated staging directory')
cid = (private/'root41/unit1.cid').read_bytes()
with (private/'root41/root.ext4').open('rb') as f:
    f.seek(1128)
    uuid = f.read(16)
pins = cid + uuid
if hashlib.sha256(pins).hexdigest() != 'f0eb0290be1546145fc9eb9e2a59b6fd7e0967183055cd94fc64c78cd951f160':
    raise SystemExit('Unrecognized migration inputs')
previous = (private/'linux58-s3/build/tangloader.bin').read_bytes()
if len(cid)!=16 or len(uuid)!=16 or cid not in previous or uuid not in previous:
    raise SystemExit('Pins do not match previous firmware')
with (stage/'.git/info/exclude').open('a') as out:
    out.write('\n/main/linux_upgrade.h\n/build/\n')
header = stage/'main/linux_upgrade.h'
header.chmod(0o600)
header.write_text('''#pragma once
#include "linux_provision.h"
static inline void linux_upgrade_boot(bool ready)
{
    static const uint8_t pins[32] = {''' + ','.join(map(str,pins)) + '''};
    if (!ready) {
        printf("Linux identity migration deferred during recovery\\n");
        return;
    }
    printf("Linux identity migration %s\\n",
           linux_provision(pins) ? "verified" : "refused");
}
''')
print('Private migration inputs matched CP58')
