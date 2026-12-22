"""Check a logged Linux transcript against the sparse simulation or saved /api/tlro JSON."""
import hashlib,json,re,sys
from pathlib import Path
offsets=[0,1,2047,2048,8388608,16777216,25165824,33552384,33554431]
if len(sys.argv)==3 and sys.argv[2]!='--tagged':
    report=json.loads(Path(sys.argv[2]).read_text())
    assert report['ok']
    expected={int(k):v for k,v in report['md5'].items()}
else:
    expected={}
    with (Path(__file__).resolve().parents[1]/'.work/native/simulation.ext2').open('rb') as f:
        for n in offsets:
            f.seek(n*512)
            block=f.read(512)
            assert len(block)==512
            if '--tagged' in sys.argv:
                block=(16777216+n).to_bytes(4,'little')+block[4:]
            expected[n]=hashlib.md5(block).hexdigest()
text=Path(sys.argv[1]).read_text()
assert re.search(r'\b16777216\s+tlcard\b',text)
parts=re.split(r'(?m)^LBA-(\d+)\s*$',text)
assert list(map(int,parts[1::2]))==offsets and set(expected)==set(offsets)
for n,chunk in zip(offsets,parts[2::2]):
    assert re.findall(r'(?m)^([0-9a-f]{32})\s+-',chunk)==[expected[n]],(n,chunk[:200])
    print('PASS relative sector',n,expected[n])
