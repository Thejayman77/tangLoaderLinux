from tlmd import parse, replay
from pathlib import Path
import sys
data = Path(sys.argv[1]).read_bytes()
m, sectors = parse(data)
assert m['count']==4257 and m['root_clusters']==2
for broken in (data[:-1], data[:49]+bytes([data[49]^1])+data[50:]):
    try: parse(broken)
    except ValueError: pass
    else: raise AssertionError
target = dict(sectors)
target[96]=bytes([255])*512
writes=[]
def write(lba, sector):
    target[lba]=sector
    writes.append(lba)
    return True
for lba in (64,4191):
    target[lba]=bytes([33])*512
    try: replay(data,m['archive_sha256'],m['cid'],target.get,write)
    except ValueError: pass
    else: raise AssertionError
    assert not writes
    target[lba]=sectors[lba]
for cid in ('bad',m['cid']):
    try: replay(data,m['archive_sha256'],cid,target.get,write)
    except ValueError:
        assert cid=='bad' and not writes
assert target==sectors and writes==[96]
print('PASS independent manifest and hash verification, tamper, truncation, wrong CID, stale guards and single FAT sector repaired')
