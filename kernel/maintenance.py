from pathlib import Path
import sys,subprocess as sp,hashlib,struct,zlib,shutil
sys.path.insert(0,'tools')
from bundle import bundle
root=Path('.work/rw40')
def node(name,mode,data=b'',major=0,minor=0):
    name=name.encode()+b'\0'
    head=b'070701'+b''.join(b'%08X'%x for x in (1,mode,0,0,1,0,len(data),0,0,major,minor,len(name),0))+name
    return head+bytes(-len(head)%4)+data+bytes(-len(data)%4)
for mode in ['normal','force']:
    d=root/mode
    d.mkdir(exist_ok=True)
    init=b''.join(node(n,0o40755) for n in ['dev','proc','etc','sys'])+node('dev/console',0o20600,b'',5,1)
    init+=node('etc/e2fsck.conf',0o100644,b'[options]\n readahead_kb = 0\n')
    if mode=='force':init+=node('force',0o100444)
    init+=node('init',0o100755,(root/'init').read_bytes())+node('e2fsck',0o100755,Path('.work/rw38/e2fsck').read_bytes())+node('TRAILER!!!',0)
    k=(root/'result/arch/riscv/boot/Image').read_bytes()
    assert max(len(k),struct.unpack_from('<Q',k,16)[0])<=0x300000
    (d/'Image').write_bytes(k.ljust(0x300000,b'\0')+init)
    for n in ['probe.dtb','opensbi.bin.tangnano20k']:shutil.copy(Path('.work/cardwrite')/n,d/n)
    sp.run(['fdtput','-t','x',d/'probe.dtb','/chosen','linux,initrd-end',hex(0x40300000+len(init))],check=True)
    sp.run(['fdtput',d/'probe.dtb','/soc/card@f0008000','tangloader,maintenance'],check=True)
    if mode=='normal':
        b=bundle(*[(d/n).read_bytes() for n in ['Image','probe.dtb','opensbi.bin.tangnano20k']])
        (root/'CHECK.TLX').write_bytes(b)
        print(len(b),hashlib.sha256(b).hexdigest(),hex(zlib.crc32(b[4:])))
    if not (d/'blank.ext4').exists():(d/'blank.ext4').symlink_to('../../rw38/replay/blank.ext4' if mode=='normal' else '../../rw38/blank.ext4')
s=Path('.work/rw39/mount2/boot.cpp').read_text().replace('if(log.ends_with("CHECK_OK"))card.save=true;', '''if(log.ends_with("CHECK_OK") && card.p.report!=0x700) return 10;''')
s=s.replace('        if(card.p.released){','''        static unsigned prev=0;
        if(prev!=card.p.report){
            prev=card.p.report;
            std::cerr<<t<<" mailbox "<<prev<<"\\n";
            if(prev==0x700)card.save=true;
            else if((prev>>8)==7)return 11;
        }
        if(card.p.released){''')
(root/'boot.cpp').write_text(s)
shutil.copy('.work/rw38/check_model.h',root)
