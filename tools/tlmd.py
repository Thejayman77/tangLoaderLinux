"""Verify a tangLoader metadata archive and print its LBA/SHA-256 manifest."""
import argparse
import hashlib
import json
import struct
from pathlib import Path


def require(test, why):
    if not test:
        raise ValueError(why)


def parse(raw):
    require(32 <= len(raw) <= 32 + 8192 * 548, 'archive length')
    magic, cid, sectors, count = struct.unpack_from('<8s16sII', raw)
    require(magic == b'TLMD0001' and len(raw) == 32 + 548 * count, 'bad header')
    require(sectors > 1 and any(cid), 'identity')
    blocks, hashes = {}, {}
    for offset in range(32, len(raw), 548):
        record = raw[offset:offset + 516]
        lba, = struct.unpack_from('<I', record)
        digest = hashlib.sha256(record).digest()
        require(digest == raw[offset + 516:offset + 548], 'sector hash')
        require(lba < sectors and lba not in blocks, 'duplicate or invalid LBA')
        blocks[lba] = record[4:]
        hashes[lba] = digest.hex()
    require(0 in blocks and blocks[0][510:] == b'\x55\xaa', 'missing MBR')
    slots=[]
    for i in range(446,510,16):
        p=blocks[0][i:i+16]
        if not any(p):continue
        first,size=struct.unpack_from('<II',p,8)
        require(p[0] in (0,128) and p[4] not in (0,5,15,133,238) and first and size and first+size<=sectors,'invalid partition')
        require(all(first>=y or first+size<=x for x,y in slots),'overlap')
        slots.append((first,first+size))
    base,span=struct.unpack_from('<II',blocks[0],454)
    require(blocks[0][450] in (11,12) and base in blocks,'missing DOS BPB')
    mbr, boot = blocks[0], blocks[base]
    spc, res, copies = struct.unpack_from('<BHB', boot, 13)
    start, length, fat = struct.unpack_from('<III', boot, 28)
    root, = struct.unpack_from('<I', boot, 44)
    require(boot[510:] == b'\x55\xaa' and boot[11:13] == b'\0\2' and start == base, 'BPB')
    require(0 < spc <= 128 and not spc & (spc-1) and copies == 2 and not boot[40] & 128, 'FAT layout')
    meta = res + 2 * fat
    require(res and fat and meta < count and meta < length <= span, 'bounds')
    clusters = (length-meta)//spc
    require(65525 <= clusters <= fat*128-2, 'cluster count')
    expected = [0, *range(start, start+meta)]
    require(list(blocks)[:len(expected)] == expected, 'reserved region or FAT missing')
    for i in range(start+res, start+res+fat):
        require(blocks[i] == blocks[i+fat], 'FAT disagreement')
    seen = set()
    while root < 0x0ffffff8:
        require(2 <= root < clusters+2 and root not in seen and len(expected)+spc <= count, 'root chain')
        seen.add(root)
        base = start+meta+(root-2)*spc
        expected.extend(range(base,base+spc))
        root = struct.unpack_from('<I',blocks[start+res+root//128],4*(root%128))[0] & 0x0fffffff
    require(seen and list(blocks) == expected, 'unexpected sector set')
    return {'archive_sha256':hashlib.sha256(raw).hexdigest(), 'cid':cid.hex(),
            'sectors':sectors, 'count':count, 'root_clusters':len(seen),
            'sha256_le32_lba_and_data':hashes}, blocks


def replay(raw, trusted_sha256, cid, read, write):
    """For an offline sector backend. Identity and digest must come from outside the archive."""
    manifest, blocks = parse(raw)
    require(manifest['cid'] == cid and manifest['archive_sha256'] == trusted_sha256, 'wrong card or archive')
    start, = struct.unpack_from('<I',blocks[0],454)
    boot = blocks[start]
    fsinfo, = struct.unpack_from('<H',boot,48)
    reserved, = struct.unpack_from('<H',boot,14)
    fat, = struct.unpack_from('<I',boot,36)
    require(0 < fsinfo < reserved, 'missing FSInfo')
    data = start+reserved+2*fat
    for lba in blocks:
        if lba in (0,start,start+fsinfo) or lba >= data:
            require(read(lba)==blocks[lba], 'card changed since backup')
    require(any(all(read(start+reserved+copy*fat+i)==blocks[start+reserved+i] for i in range(fat))
                for copy in (0,1)), 'neither FAT agrees with backup')
    for lba in reversed(blocks):
        before = read(lba)
        require(len(before) == 512, 'sector unavailable')
        if before != blocks[lba]:
            require(write(lba, blocks[lba]) and read(lba) == blocks[lba], 'restore failed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    args = parser.parse_args()
    print(json.dumps(parse(args.archive.read_bytes())[0], indent=2))
