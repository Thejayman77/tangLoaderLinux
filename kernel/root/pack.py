from pathlib import Path
import struct,subprocess as sp,sys,hashlib
sys.path.insert(0,'tools')
from bundle import bundle
import os,gzip
build=os.getenv('TL_ROOT_BUILD','root41')
assert build in ('root41','distro59','distro92','v2root')
d=Path('.work')/build
exec(Path('kernel/maintenance.py').read_text().split('def node')[1].split('for mode')[0].join(['def node','']))
free=bytearray(1<<22)
for line in (d/'map').read_text().splitlines():
 if not line.startswith('  Free blocks:'):continue
 for part in line.split(':')[1].strip().split(', '):
  span=list(map(int,part.split('-')))
  a,b=span[0],span[-1]
  free[a:b+1]=bytes([1])*(b+1-a)
used=[x for x in range(1,len(free)) if not free[x]]+[0]
assert 0 < len(used) < 32768
assert len(used)==(1<<22)-int(next(line.split()[-1] for line in (d/'map').read_text().splitlines() if line.startswith('Free blocks:')))
print('Allocated blocks',len(used))
blocks=bytearray(struct.pack('<I',len(used)))
with open(d/'root.ext4','rb') as f:
 for x in used:
  f.seek(x*4096)
  data=f.read(4096)
  assert len(data)==4096
  if data==bytes(4096):blocks+=struct.pack('<I',x|1<<31)
  else:blocks+=struct.pack('<I',x)+data
if build=='v2root':
 from standalone import standalone
 standalone(d,bytes(blocks),used)
 sys.exit(0)
for name in (['INSTALL'] if build=='distro92' else ['TLRW','INSTALL']):
 if build=='distro59' and name=='TLRW':
  # Keep the matching network and USB kernel, including the network init.
  base=Path('.work/usb55')
  b=(base/'TLU55.TLX').read_bytes()
  assert hashlib.sha256(b).hexdigest()=='6eeb750cc20fcffafea442e17a52c58d3c17e63c39e16db3cedea216b30353df'
  (d/'TLRW.TLX').write_bytes(b)
  image=(base/'Image').read_bytes()
  init=image[image.index(b'07070100000001000041ED'):]
  assert init.count(b'/dev/tlcard\0')==1
  (d/'TLRW.cpio').write_bytes(init.replace(b'/dev/tlcard\0',b'/dev/vda'+bytes(4)))
  print(name,len(b),hashlib.sha256(b).hexdigest())
  continue
 sp.run(['.work/userland/bin/rv32-gcc','-s','-Wall','-Werror',*(['-DINSTALL',*(['-DSETUP_REBOOT'] if build!='root41' else [])] if name=='INSTALL' else []),'kernel/root/init.c','-o',d/'init'],check=True)
 init=node('dev',0o40755)+node('new',0o40755)+node('dev/console',0o20600,b'',5,1)
 init+=node('init',0o100755,(d/'init').read_bytes())
 if name=='INSTALL':init+=node('blocks',0o100400,bytes(blocks))
 init+=node('TRAILER!!!',0)
 assert init.count(b'/dev/tlcard\0')==1
 guest=init.replace(b'/dev/tlcard\0',b'/dev/vda'+bytes(4))
 if build!='root41' and name=='INSTALL':
  init=gzip.compress(init,mtime=0)
  guest=gzip.compress(guest,mtime=0)
 (d/(name+'.cpio')).write_bytes(guest)
 k=Path('.work/rw39/nano/Image').read_bytes()
 assert len(k)<=0x300000
 dt=d/'probe.dtb'
 dt.write_bytes(Path('.work/cardwrite/probe.dtb').read_bytes())
 if build!='root41' and name=='INSTALL':
  args=sp.check_output(['fdtget',dt,'/chosen','bootargs'],text=True).strip()
  sp.run(['fdtput','-t','s',dt,'/chosen','bootargs',args+' rootfstype=ramfs'],check=True)
 sp.run(['fdtput','-t','x',dt,'/chosen','linux,initrd-end',hex(0x40300000+len(init))],check=True)
 b=bundle(k.ljust(0x300000,b'\0')+init,dt.read_bytes(),Path('.work/cardwrite/opensbi.bin.tangnano20k').read_bytes())
 (d/(name+'.TLX')).write_bytes(b)
 print(name,len(b),hashlib.sha256(b).hexdigest())
