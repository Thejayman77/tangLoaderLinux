import hashlib,zlib,struct,subprocess
from pathlib import Path
d=Path('.work/boot42')
vectors=[]
for n in range(21,151):
 b=hashlib.shake_256(bytes([n])).digest(n-4)
 vectors.append(struct.pack('<I',zlib.crc32(b))+b)
vectors+= [Path('.work/root41/TLRW.TLX').read_bytes()]
vectors.append(Path('.work/rw40/CHECK.TLX').read_bytes())
b=vectors[4]
vectors.extend([b[:-1]+bytes([b[-1]^1]),b])
(d/'vectors').write_bytes(b''.join(struct.pack('<I',len(b))+b for b in vectors))
a=subprocess.check_output(['obj/Vboot_stream'],cwd=d,text=True).splitlines()
for i,b in enumerate(vectors):
 good=zlib.crc32(b[4:])==int.from_bytes(b[:4],'little')
 want=hashlib.sha256(b).hexdigest() if good else 'denied'
 assert a[i]==want,(len(b),a[i],want)
print('PASS',len(a),'vectors including actual root TLX, all padding lengths, abort and CRC rejection')
