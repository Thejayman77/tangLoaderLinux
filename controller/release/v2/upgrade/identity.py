"""Pass a completed CP67 binding to CP97 using the shipped C headers."""
from pathlib import Path
import subprocess
import tempfile
import zipfile
from build import WORK, sha

source = r'''
#include <assert.h>
#include <stdint.h>
struct extent { uint32_t base, count; uint8_t cid[16]; };
#define LINUX_ID_PATH "test.id"
#include "binding.h"
int main(void) {
    struct extent card = {16785408, SD_LINUX_LENGTH, {1,3,7}};
    uint8_t sb[1024];
    assert(fread(sb,1,sizeof sb,stdin)==sizeof sb);
#if RELEASE == 67
    assert(setup_new() && setup_volume(sb));
    assert(location_ok(&card,true,false));
    assert(setup_stage(card.cid));
    assert(setup_match(card.cid,sb,true));
#else
    assert(!setup_new() && !setup_volume(sb));
    assert(location_ok(&card,true,true));
    assert(setup_match(card.cid,sb,true));
    card.base+=8192;
    assert(!location_ok(&card,true,false));
    card.cid[2]++;
    assert(!setup_match(card.cid,sb,true));
    card.cid[2]--;
    assert(fread(sb,1,sizeof sb,stdin)==sizeof sb);
    assert(setup_volume(sb) && !setup_match(card.cid,sb,true));
#endif
}
'''

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    with (WORK/'distro59/root.ext4').open('rb') as disk:
        disk.seek(1024)
        old = disk.read(1024)
    new = (WORK/'v2root/sb.fixture').read_bytes()[1024:2048]
    for version in ('67','97'):
        release = WORK / ('release'+version)
        archive = release/'controller-source.zip'
        assert sha(archive.read_bytes())+'  controller-source.zip' in (release/'SHA256SUMS').read_text().splitlines()
        with zipfile.ZipFile(archive) as z:
            for name in ('binding','linux_identity','linux_setup','linux_provision','portable','sdplan'):
                (root/(name+'.h')).write_bytes(z.read('tangloader/main/'+name+'.h'))
        subprocess.run(['cc','-Wall','-Werror','-DRELEASE='+version,'-x','c','-','-o','verify'],
                       cwd=root,input=source.encode(),check=True)
        subprocess.run(['./verify'],cwd=root,input=old+new,check=True)
        records = {p.name:p.read_bytes() for p in root.glob('test.id*')}
        if version == '67':
            saved = records
        else:
            assert saved == records and len(saved)==2
print('PASS completed CP67 binding accepted unchanged by CP97, moved partition, wrong card and replacement UUID rejected')
