"""Build a local, verified test kit. No controller or removable media access."""
from pathlib import Path
from hashlib import sha256
from struct import pack, unpack_from
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import subprocess
import sys
import tempfile
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORK = ROOT / '.work'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def proof(blob):
    crc, magic, kernel, dtb, sbi = unpack_from('<I4sIII', blob)
    require(magic == b'TLX1' and kernel + dtb + sbi + 20 == len(blob), 'Invalid TLX layout')
    require(zlib.crc32(blob[4:]) == crc, 'Bad TLX body CRC')
    return pack('<4I', 16785408, 33554432, len(blob), crc) + sha256(blob).digest()


def core_header(tlc):
    magic, length, crc, _, _, _, size, fmt = unpack_from('<8I', tlc)
    require(magic == 0x32434c54 and size == len(tlc)-128 and fmt == 1, 'Invalid TLC')
    bits = zlib.decompress(tlc[128:], -15)
    require(len(bits) == length and zlib.crc32(bits) == crc, 'Bad FPGA configuration')
    require(sha256(tlc).hexdigest() == '99fcf115f4feb3772da0bc4921483c7577abe87e85d70cbbbd7f8749a2f3fe85',
            'Expected console-free 2193')
    return tlc[:128]


def kit(stage):
    main = stage / 'main'
    firmware = (stage/'build/tangloader.bin').read_bytes()
    require(firmware[48:80].rstrip(b'\0') == b'linux-rc67' and
            firmware[80:112].rstrip(b'\0') == b'tangloader', 'Wrong S3 build')
    require(sha256(firmware[:-32]).digest() == firmware[-32:], 'Bad ESP image digest')
    tlc = (WORK/'net46/linux.tlc').read_bytes()
    images = [(WORK/path).read_bytes() for path in
              ('usb55/TLU55.TLX','rw40/CHECK.TLX','distro59/INSTALL.TLX')]
    header = core_header(tlc)
    proofs = [proof(b) for b in images]
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp)/'pins'
        subprocess.run(['cc','-Wall','-Werror','-std=gnu11','-I',main,
                        HERE/'pins.c',main/'lease.c','-o',exe],check=True)
        result = subprocess.run([exe],input=header+b''.join(proofs),capture_output=True,check=True)
        paths = result.stdout.decode('ascii').splitlines()
        for i in range(3):
            bad = proofs.copy()
            bad[i] = bad[i][:-1] + bytes([bad[i][-1]^1])
            require(subprocess.run([exe],input=header+b''.join(bad),capture_output=True).returncode == 2,
                    'Mismatched bundle passed pin verification')
    require(paths == ['0:/ROMS/LINUX/'+n+'.TLX' for n in ('TLU55','CHECK','INSTALL')],
            'Unexpected SD layout')
    files = {'controller/tangloader.bin':firmware, 'core/Linux.tlc':tlc,
             'CARD-PREP.md':(ROOT/'CARD-PREP.md').read_bytes(),
             'README.txt':(HERE/'kit.txt').read_bytes()}
    files.update({'sd/'+path[3:]:b for path,b in zip(paths,images)})
    files['SHA256SUMS'] = ''.join(f'{sha256(b).hexdigest()}  {name}\n'
                                  for name,b in sorted(files.items())).encode()
    return files


def build(stage):
    files = kit(stage)
    target = stage/'linux-rc67-test.zip'
    with tempfile.TemporaryDirectory(dir=stage) as tmp:
        archive = Path(tmp)/target.name
        with ZipFile(archive,'w') as z:
            for name,data in sorted(files.items()):
                z.writestr(ZipInfo(name),data,compress_type=ZIP_DEFLATED)
        with ZipFile(archive) as z:
            require(z.namelist()==sorted(files) and all(z.read(k)==v for k,v in files.items()),
                    'Archive readback mismatch')
        archive.replace(target)
    print('PASS firmware digest, core, all three pinned bundles, mismatched digest rejection and ZIP readback')
    print(sha256(target.read_bytes()).hexdigest(), target)


if __name__ == '__main__':
    build(Path(sys.argv[1]).resolve())
