"""Validate two independent offline VFAT mounts. Each child takes one sector."""
from pathlib import Path
import re
d=Path('evidence/usb55')
s=(d/'sim.log').read_text().replace('\r','')
s=re.sub(r'\x1b\[[0-9;]*m','',s)
assert 'released at ' in (d/'events.log').read_text()
assert not re.search('I/O error|Kernel panic|corrupted directory|mount: mounting|No such file',s)
mounts=re.findall('^/dev/tlusb1 /mnt/usb vfat ro,.*$',s,re.M)
assert len(mounts)==2 and 'tl_fastdir' not in mounts[0] and 'tl_fastdir' in mounts[1]
assert len(re.findall('^USB51_verified$',s,re.M))==2
reads=[]
for mode,part in zip(('default','tl_fastdir'),s.split('~ # grep tlusb /proc/mounts\n')[1:],strict=True):
    before,after=map(int,re.findall(r'cat /sys/class/net/tl0/drive\n([0-9]+)',part))
    rows=re.findall(r'^d[rwx-]{9}\s+(\d+)\s+.*?\s+d(\d+)$',part,re.M|re.I)
    assert sorted(int(i) for _,i in rows)==list(range(1,22)),rows
    assert all(int(n)==(2 if mode=='default' else 1) for n,_ in rows)
    reads.append(after-before)
    print(mode,'21 children, ls -l sectors',after-before)
# A normal root link count can prime the FAT before the first measurement.
assert reads[0]>=21 and 0<reads[1]<=4
print('PASS cold scans, link counts, nested file reads, detach and save')

import hashlib
h=hashlib.sha256(Path('.work/usb55/pair.bin').read_bytes()).hexdigest()
assert s.count(h)==2
pairs=(d/'events.log').read_text().count("echo 1048 bytes")
assert pairs>=8
print('PASS both file hashes and',pairs,'paired replies')
assert "mode=2 crc=1" in s and "mode=3 crc=1" in s
