"""Compare two internal RC97 kits without assuming identical ESP build times."""
from hashlib import sha256
from pathlib import Path
import sys
from preflight import archive, require, manifest


def read(folder):
    kit = 'linux-rc97-internal.zip'
    source = 'controller-source.zip'
    sums = manifest((folder/'SHA256SUMS').read_bytes())
    for name in (kit,source):
        require(sha256((folder/name).read_bytes()).hexdigest()==sums[name],name)
    return archive(folder/kit),archive(folder/source)


def firmware(data):
    require(data[0]==0xe9 and data[12:14]==b'\x09\x00' and data[23]==1,'S3 header')
    require(data[48:80].rstrip(b'\0')==b'linux-rc97','S3 version')
    require(sha256(data[:-32]).digest()==data[-32:],'ESP image SHA256')
    offset, checksum = 24, 0xef
    for _ in range(data[1]):
        size = int.from_bytes(data[offset+4:offset+8],'little')
        offset += 8
        for byte in data[offset:offset+size]:
            checksum ^= byte
        offset += size
    require((offset|15)==len(data)-33 and data[-33]==checksum,'segment checksum')
    # ESP app descriptor starts at 32. Skip only time, date and ELF digest.
    return data[:112]+data[144:176]+data[208:-33]


old, a = read(Path(sys.argv[1]))
new, b = read(Path(sys.argv[2]))
image = 'controller/tangloader.bin'
x,y = old.pop(image),new.pop(image)
require(old==new,'non-firmware kit payload changed')
require(firmware(x)==firmware(y),'firmware changed outside build metadata')
print('PASS',len(old),'identical kit files plus',len(x),'byte firmware,',
      sum(i!=j for i,j in zip(x,y)),'changed timestamp/digest/checksum bytes')
for key in ('loader.patch','README.txt','BASE-HEAD','BASE.sha256','tangloader/dependencies.lock'):
    a.pop(key)
    b.pop(key)
b.pop('PROFILE-HEAD')
require(a==b,'unexpected change in exported controller sources or notices')
print('PASS identical controller files and notices excluding updated Git provenance, patch and lock')
