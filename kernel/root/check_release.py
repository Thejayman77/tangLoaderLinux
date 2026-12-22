from pathlib import Path
import struct,subprocess,os
root=Path('.work/root41')
b=(root/'vex/updates').read_bytes()
assert len(b)%520==0
# Use a private sparse file only. Copy exactly the allocated blocks.
with open(root/'released.img','xb') as out, open(root/'root.ext4','rb') as disk:
 out.truncate(16<<30)
 free=bytearray(1<<22)
 for line in (root/'map').read_text().splitlines():
  if line.startswith('  Free blocks:'):
   for span in line.split(':')[1].strip().split(', '):
    s=list(map(int,span.split('-')))
    free[s[0]:s[-1]+1]=bytes([1])*(s[-1]-s[0]+1)
 for i,unused in enumerate(free):
  if unused:continue
  out.seek(i*4096);disk.seek(i*4096);out.write(disk.read(4096))
 for off,sector in struct.iter_unpack('<Q512s',b):
  assert off%512==0 and off<16<<30
  out.seek(off);out.write(sector)
e=Path('.work/native/e2fsprogs/1.47.4').resolve()
os.environ['DYLD_LIBRARY_PATH']=str(e/'lib')+':/opt/homebrew/opt/gettext/lib'
subprocess.run([e/'sbin/e2fsck','-fn',root/'released.img'],check=True)
