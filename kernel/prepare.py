from pathlib import Path
import os, struct, subprocess, shutil
src=Path('.work/expanded')
rw=os.getenv('TL_WRITE_SIM')=='1'
out=Path('.work/cardwrite' if rw else '.work/cardboot')
out.mkdir(exist_ok=True)
base=src.joinpath('Image').read_bytes()
start=1226644
end=1621732
assert base[start:start+6]==b'070701' and base[end-14:end-4]==b'TRAILER!!!'
def node(name, mode, major=0, minor=0, data=b''):
    name=name.encode()+b'\0'
    entry=b'070701'+b''.join(b'%08X'%v for v in (1,mode,0,0,1,0,len(data),0,0,major,minor,len(name),0))+name
    return entry+bytes(-len(entry)%4)+data+bytes(-len(data)%4)
rc=b'#!/bin/sh\nmount -t devtmpfs devtmpfs /dev\nmkdir -p /dev/pts /dev/shm\nmount -a\nuname -srm >/dev/console\n'
if rw:
    rc+=b'echo 262144 > /proc/sys/vm/dirty_bytes\necho 200 > /proc/sys/vm/dirty_expire_centisecs\necho 100 > /proc/sys/vm/dirty_writeback_centisecs\n'
init=base[start:end]+base[0x200000:]+node('dev/console',0o20600,5,1)+node('etc/init.d/rcS',0o100755,data=rc)+node('TRAILER!!!',0)
kernel=(Path('.work/rw40/result' if rw else '.work/kernel/result')/'arch/riscv/boot/Image').read_bytes()
offset=0x300000
assert max(len(kernel),struct.unpack_from('<Q',kernel,16)[0])<=offset
(out/'Image').write_bytes(kernel.ljust(offset,b'\0')+init)
for name in ('probe.dtb','opensbi.bin.tangnano20k'):
    shutil.copy(src/name,out/name)
def put(kind,*args):
    subprocess.run(['fdtput',*kind.split(),out/'probe.dtb',*args],check=True)
for key,addr in [('start',offset),('end',offset+len(init))]:
    put('-t x','/chosen','linux,initrd-'+key,format(0x40000000+addr,'x'))
put('-t s','/cpus/cpu@0','riscv,isa','rv32ima_zicsr_zifencei')
put('-t s','/chosen','bootargs','earlycon=liteuart,0xf0001000 console=liteuart0'+(' bdev_allow_write_mounted=0' if rw else ''))
node='/soc/card@f0008000'
put('-c',node)
put('-t x',node,'reg','f0008000','400')
put('-t x',node,'interrupts','3')
put('-t s',node,'compatible','tangloader,card-ro')
s=Path('sim/boot.cpp').read_text().replace('static uint32_t mem','#include "card_model.h"\nstatic uint32_t mem')
s=s.replace('bool sent=false;', 'static Card card;').replace('200000000','400000000')
# LiteX level events. The simulated TX sink is permanently ready.
s=s.replace('c.interrupts=', 'pending |= 1; c.interrupts=').replace('enable)?2:0;', 'enable)?2:0; c.interrupts |= card.p.irq?8:0;').replace('case 12:r=rx.empty()?0:2;', 'case 12:r=rx.empty()?1:3;')
s=s.replace('c.peripheral_DAT_MISO=r;', """
        c.peripheral_DAT_MISO=r;
        card.tick(t,req && a>=0xf0008000 && a<0xf0008400,c,a);
        """)
s=s[:s.index('if(!sent')]+r'''
                        if(log.ends_with("# ")){
                            switch(card.step++){
                            case 0:rx="head -3 /proc/meminfo; cat /proc/partitions\r";break;
                            case 1:
                                if(std::getenv("TL_RAW")){
                                    rx="for n in 0 1 2047 2048 8388608 16777216 25165824 33552384 33554431; do echo LBA-$n; dd if=/dev/tlcard bs=512 skip=$n count=1 | md5sum; done\r";
                                    card.step=4;
                                    break;
                                }
                                card.begin=t;rx="mount -t ext2 -o ro /dev/tlcard /mnt && cat /mnt/proof\r";break;
                            case 2:
                                std::cerr<<(t-card.begin)<<" cycles through mount command and proof\n";
                                card.begin=t;
                                rx=card.inject?"echo live-$$\r":"md5sum /mnt/blob\r";break;
                            case 3:
                                if(!card.inject)std::cerr<<(t-card.begin)<<" cycles for digest command\n";
                                rx="head -3 /proc/meminfo\r";break;
                            default:std::cerr<<card.requests<<" sector requests, "<<t<<" cycles\n";std::cerr<<card.clocks<<" wire clocks at 48MHz\n";return card.requests && (!card.inject || card.requests==4)?0:7;
                            }
                            pending|=2;
                        }
                        '''+s[s.index('if(log.find'):]
(out/'boot.cpp').write_text(s)
