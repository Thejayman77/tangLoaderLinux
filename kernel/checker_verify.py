"""Verify only copy-on-write simulation artifacts under .work/rw38."""
from pathlib import Path
import re,subprocess,os
root=Path('.work/rw38').resolve()
tools=Path(os.environ.get('E2FSPROGS',root.parent/'native/e2fsprogs/1.47.4'))
os.environ['DYLD_LIBRARY_PATH']=str(tools/'lib')+':/opt/homebrew/opt/gettext/lib'
def run(name,*args):
    return subprocess.check_output([tools/'sbin'/name,*args],stderr=subprocess.STDOUT)
for case in ['normal','replay','force']:
    d=root if case=='force' else root/case
    log=(d/(case+'.log')).read_text()
    stats=(d/(case+'.stats')).read_text()
    assert 'CHECK_OK' in log and 'status 0' in log
    peak=int(re.search(r'peak (\d+) KiB',log)[1])
    assert peak>0
    events=list(map(int,re.findall(r'^(\d+) checker event',stats,re.M)))
    end,reads,writes=map(int,re.search(r'released at (\d+) cycles, reads (\d+) sectors, writes (\d+)',stats).groups())
    assert writes==stats.count(' write sector ')
    if case=='force':
        for p in range(1,6): assert 'progress %d '%p in log
    print(case,'peak KiB',peak,'init to result seconds',round((events[-1]-events[0])/48e6,3),
          'boot through release seconds',round(end/48e6,3),'sectors read',reads,'written',writes)
    updates=(d/'updates').read_bytes()
    assert len(updates)%520==0
    original=(d/'blank.ext4').resolve()
    assert original.is_relative_to(root) and original.is_file() and original.stat().st_size==16*1024**3
    out=d/'checked.ext4'
    assert not out.exists() and not out.is_symlink()
    subprocess.run(['cp','-c',original,out],check=True)
    with out.open('r+b') as f:
        for i in range(0,len(updates),520):
            offset=int.from_bytes(updates[i:i+8],'little')
            assert offset%512==0 and offset<16*1024**3
            f.seek(offset);f.write(updates[i+8:i+520])
    assert b'needs_recovery' not in run('dumpe2fs','-h',out)
    print(run('e2fsck','-fn',out).decode().splitlines()[-1])
    if case=='replay':
        assert b'needs_recovery' in run('dumpe2fs','-h',original)
        data=subprocess.check_output([tools/'sbin/debugfs','-R','cat /probe',out])
        assert data==(d/'after').read_bytes()
        print('PASS journal replay restored the expected 4096 bytes')
