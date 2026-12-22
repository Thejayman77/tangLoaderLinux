"""Read-only V2 file comparison. Never launches firmware or edits a card."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile
import argparse

def require(test, reason):
    if not test:
        raise ValueError(reason)

def manifest(data):
    result = {}
    for line in data.decode().splitlines():
        digest, name = line.split('  ', 1)
        require(name not in result, 'Repeated filename in manifest')
        result[name] = digest
    return result

def archive(path):
    with ZipFile(path) as z:
        files = [x for x in z.namelist() if not x.endswith('/')]
        require(len(files) == len(set(x.casefold() for x in files)), 'Duplicate archive paths')
        expected = manifest(z.read('SHA256SUMS'))
        require(set(files) == set(expected) | {'SHA256SUMS'}, 'Archive file list differs')
        result = {}
        for name, digest in expected.items():
            require(not Path(name).is_absolute() and '\\' not in name and
                    not any(x in ('', '.', '..') or ':' in x for x in name.split('/')), name)
            data = z.read(name)
            require(sha256(data).hexdigest() == digest, 'Checksum mismatch for '+name)
            result[name] = data
    return result

def compare(root, files):
    require(root.is_dir(), 'Choose the mounted FAT32 root or its backup folder')
    for name, data in sorted(files.items()):
        if not name.startswith('sd/'):
            continue
        current = root
        for component in name[3:].split('/'):
            if not current.is_dir():
                yield 'conflict', name[3:]
                break
            matches = [p for p in current.iterdir() if p.name.casefold()==component.casefold()]
            if not matches:
                yield 'missing', name[3:]
                break
            if len(matches)!=1 or matches[0].is_symlink():
                yield 'conflict', name[3:]
                break
            current = matches[0]
        else:
            equal = current.is_file() and current.stat().st_size==len(data) and current.read_bytes()==data
            yield 'identical' if equal else 'conflict', name[3:]

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kit', type=Path)
    parser.add_argument('root', type=Path)
    args=parser.parse_args()
    entries=archive(args.kit)
    require('sd/ROMS/LINUX/TLU77.TLX' in entries, 'Expected the V2 internal Linux kit')
    counts=dict(missing=0, identical=0, conflict=0)
    for status,name in compare(args.root,entries):
        print(f'{status:10} {name}')
        counts[status]+=1
    print('Files only. Partition layout, firmware and free space are unchecked.')
    print(counts)
    if counts['conflict']:
        print('Stop. Preserve existing files and review each conflict before copying.')
        raise SystemExit(2)
