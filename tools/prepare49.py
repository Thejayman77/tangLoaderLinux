from pathlib import Path
import struct,zlib,hashlib
d=Path('.work/console49')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def slot(p):
 b=Path(p).read_bytes()
 magic,size,crc,_,uc=struct.unpack_from('<5I',b)
 assert magic==0x32434c54 and size==907418 and crc and uc
 return crc,uc
oldcore=Path('.work/net46/linux.tlc')
oldfw=Path('.work/linux47-s3/build/tangloader.bin')
newfw=Path('.work/linux49-s3/build/tangloader.bin')
newcore=d/'linux.tlc'
m=Path('.work/linux49-s3/main')
assert sha(oldcore)=='99fcf115f4feb3772da0bc4921483c7577abe87e85d70cbbbd7f8749a2f3fe85'
assert sha(oldfw)=='cc655a18585b79f43ad0b02727dac8cf6979b9d2421b3a64a94ed321502bfcd1'
assert (d/'dev.key').read_bytes() in newfw.read_bytes() and b'linux-dev49\0' in newfw.read_bytes()
crc,uc=slot(newcore)
assert slot(oldcore)!=(crc,uc)
assert f'h->data_crc32=={crc}u && h->usercode=={uc}u' in (m/'linux_slot.h').read_text()
for f in ('lease.c','cardfs.c','tl_bridge.c','menu.c','ops.c'):
 assert (m/f).read_bytes()==(Path('.work/linux47-s3/main')/f).read_bytes(),f
s=Path('.work/net47/update.py').read_text()
for a,b in [('linux-net47','linux-dev49'),('linux-net46','linux-net47'),('linux47-s3','linux49-s3'),('linux46-s3','linux47-s3'),(sha(oldfw),sha(newfw)),(sha('.work/linux46-s3/build/tangloader.bin'),sha(oldfw))]:
 assert a in s
 s=s.replace(a,b)
(d/'update.py').write_text(s)
s=Path('.work/net46/live.py').read_text().replace('linux-net46','linux-dev49').replace('.work/net46/linux.tlc','.work/console49/linux.tlc').replace('0xf36bf7f8','0x4ae8c866').replace('TLN46','TLN47').replace('.work/boot43/linux.tlc',str(oldcore)).replace(sha('.work/boot43/linux.tlc'),sha(oldcore)).replace('range(60)','range(150)')
s=s.replace(" print(api('cores?id=14',image));newslot()",f""" assert api('cores')[-1]['usercode']==0x2193 and hashlib.sha256(image).hexdigest()=='{sha(newcore)}'
 print(api('cores?id=14',image));newslot()""")
(d/'live.py').write_text(s)
print('slot 14',hex(crc),hex(uc))
for p in (oldcore,oldfw,newcore,newfw):print(sha(p),p)
