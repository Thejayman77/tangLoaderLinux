"""Independent inspection of the two VexRiscv write overlays and QEMU traces."""
from pathlib import Path
import subprocess as sp,re,os,tempfile
root=Path('.work/rw39').resolve()
tools=Path(os.getenv('E2FSPROGS',root.parent/'native/e2fsprogs/1.47.4'))
os.environ['DYLD_LIBRARY_PATH']=str(tools/'lib')+':/opt/homebrew/opt/gettext/lib'
for case in ['empty','pop']:
    s=Path('evidence/partitions39',case+'.virt').read_text()
    assert 'CHECK_OK' in s and 'status 0' in s and '/8192K available' in s
    peak=re.search(r'peak (\d+) KiB',s)[1]
    print(case,'RV32 virt peak RSS KiB',peak)
    for kind in ('read','write'):
        tag='virtio_blk_handle_'+kind
        counts=re.findall('^'+tag+r' .* nsectors (\d+)$',s,re.M)
        assert counts and len(counts)==s.count(tag)
        print(kind,sum(map(int,counts))/2,'KiB')
for case,wd in [('empty',root),('mount',root/'mount2')]:
    stats=(wd/(case+'.stats')).read_text()
    log=(wd/(case+'.log')).read_text()
    assert 'CHECK_OK' in log and 'panic' not in log
    end,reads,writes=map(int,re.search(r'released at (\d+) cycles, reads (\d+) sectors, writes (\d+)',stats).groups())
    assert writes==stats.count(' write sector ')
    events=list(map(int,re.findall(r'^(\d+) checker event',stats,re.M)))
    print(case,'VexRiscv init to result seconds',round((events[-1]-events[0])/48e6,3),
          'boot through release seconds',round(end/48e6,3),'read KiB',reads/2,'written KiB',writes/2)
    if case=='mount':
        assert 'SYNCED' in log and 'data=ordered' in log
        print('available KiB before, mounted, after sync',re.findall(r'MemAvailable:\s+(\d+)',log))
    else:print('checker peak RSS KiB',re.search(r'peak (\d+) KiB',log)[1])
    src=(wd/'blank.ext4').resolve()
    assert src.is_relative_to(root) and src.is_file() and src.stat().st_size==16*1024**3
    with tempfile.TemporaryDirectory(dir=wd) as tmp:
        out=Path(tmp)/'check.ext4'
        sp.run(['cp','-c',src,out],check=True)
        updates=(wd/'updates').read_bytes()
        assert updates and len(updates)%520==0
        with out.open('r+b') as f:
            for i in range(0,len(updates),520):
                pos=int.from_bytes(updates[i:i+8],'little')
                assert pos%512==0 and pos<16*1024**3
                f.seek(pos);f.write(updates[i+8:i+520])
        print(sp.check_output([tools/'sbin/e2fsck','-fn',out]).decode().splitlines()[-1])
        if case=='mount':
            assert sp.check_output([tools/'sbin/debugfs','-R','cat /probe39',out])==b'test39\n'
            print('PASS file contents after freeze')
