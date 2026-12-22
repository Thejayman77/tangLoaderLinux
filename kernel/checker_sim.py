"""Build the dedicated maintenance simulation from the CP35 CPU harness."""
import subprocess,shutil,sys
from pathlib import Path
d=Path('.work/rw38') if 'normal' not in sys.argv else Path('.work/rw38/normal')
base=Path('.work/cardwrite')
def node(name,mode,data=b'',major=0,minor=0):
    name=name.encode()+b'\0'
    head=b'070701'+b''.join(b'%08X'%x for x in (1,mode,0,0,1,0,len(data),0,0,major,minor,len(name),0))+name
    return head+bytes(-len(head)%4)+data+bytes(-len(data)%4)
init=b''.join(node(n,0o40755) for n in ['dev','proc','etc'])+node('dev/console',0o20600,b'',5,1)
init+=node('etc/e2fsck.conf',0o100644,b'[options]\n readahead_kb = 0\n')
if 'force' in sys.argv:init+=node('force',0o100444)
for n in ['init','e2fsck']:init+=node(n,0o100755,(d/n).read_bytes())
init+=node('TRAILER!!!',0)
kernel=Path('.work/rw35/result/arch/riscv/boot/Image').read_bytes()
assert len(kernel)<0x300000 and len(init)<0x480000
(d/'Image').write_bytes(kernel.ljust(0x300000,b'\0')+init)
for n in ['probe.dtb','opensbi.bin.tangnano20k']:shutil.copy(base/n,d/n)
subprocess.run(['fdtput','-t','x',d/'probe.dtb','/chosen','linux,initrd-end',hex(0x40300000+len(init))],check=True)
s=Path('sim/card_rw_model.h').read_text()
s='#include <map>\n'+s
s=s.replace('unsigned step=0','uint64_t index=0; unsigned reads=0, step=0').replace(', index=0, stage',', stage')
s=s.replace('std::array<unsigned char,1048576> image{};', 'std::ifstream image{"blank.ext4",std::ios::binary}; std::map<uint64_t,std::array<unsigned char,512>> overlay;')
s=s[:s.index('p.sectors=')]+'p.sectors=33554432;\n        '+s[s.index('p.shell_idle='):]
s=s[:s.index('    void snapshot')]+s[s.index('    void tick'):]
s=s.replace('index=(lba-p.base)*512;', 'index=uint64_t(lba-p.base)*512;').replace('memcpy(reply+3,image.data()+index,512);','if(overlay.count(index))memcpy(reply+3,overlay.at(index).data(),512);else if(!image.seekg(index).read((char*)reply+3,512))throw std::runtime_error("read");reads++;')
s=s.replace('memcpy(image.data()+index,payload+3,512);writes++;','memcpy(overlay[index].data(),payload+3,512);writes++;std::cerr<<t<<" write sector "<<index/512<<"\\n";')
(d/'check_model.h').write_text(s)
s=(base/'boot.cpp').read_text().replace('card_rw_model.h','check_model.h').replace('400000000;t++','3000000000u;t++')
s=s[:s.index('if(log.ends_with("# ")')]+'''if(log.ends_with("Run /init") || log.ends_with("progress ") || log.ends_with("CHECK_OK"))
                            std::cerr<<t<<" checker event, reads "<<card.reads<<"\\n";
                        if(log.ends_with("CHECK_OK"))card.save=true;
                        if(log.ends_with("CHECK_FAILED"))return 4;
                        '''+s[s.index('if(log.find'):]
s=s[:s.index('        if(card.stage==5')]+'''        if(card.p.released){
            std::cerr<<"released at "<<t<<" cycles, reads "<<card.reads<<" sectors, writes "<<card.writes<<"\\n";
            std::ofstream out("updates",std::ios::binary);
            for(auto &v:card.overlay){
                out.write((char*)&v.first,8);out.write((char*)v.second.data(),512);
            }
            return card.reads && card.writes==card.checks && out?0:5;
        }
'''+s[s.rindex('        c.eval();\n        c.debugCd_external_clk=1;'):]
(d/'boot.cpp').write_text(s)
