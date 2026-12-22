#!/bin/bash
set -euo pipefail
cd .work/usb53
ln -sf ../net47/blank.ext4 blank.ext4
rm -f stick.img
mkfile -n 64m stick.img
python3 - <<'PY'
import struct
with open('stick.img','r+b') as f:
 f.seek(446)
 f.write(struct.pack('<B3xB3xII',0,12,2048,131072-2048))
 f.seek(510)
 f.write(b'\x55\xaa')
PY
mformat -i stick.img@@1M -F -c 1 -H 2048 ::
echo USB51_verified > note.txt
mcopy -i stick.img@@1M note.txt ::NOTE.TXT
mmd -i stick.img@@1M ::GAMES
for i in {1..21}; do mmd -i stick.img@@1M ::GAMES/D$i; done
mcopy -i stick.img@@1M note.txt ::GAMES/D1/NOTE.TXT
touch esp_random.h
python3 - <<'PY'
from pathlib import Path
s=Path('../../sim/net_echo.h').read_text().replace('size<28','size<24')
s=s.replace('bool dns=', '''if(size==24){
            static bool init;
            if(!init){insert51();init=true;}
            uint8_t out[536];
            size=usb_drive_request(b.data(),size,out);
            if(!size)abort();
            b.assign(out,out+size);
        }else{
        bool dns=''').replace('n.stream=1;', '} n.stream=1;')
Path('net_echo.h').write_text('#include "usb51.h"\n'+s)
PY
cp ../boot43/tuned/check_model.h .
sed '/#include "check_model.h"/a\
#include "net_echo.h"\
static Echo network;
s/card.tick(t,req \&\& a>=0xf0008000 \&\& a<0xf0008400,c,a);/bool bus=req \&\& a>=0xf0008000 \&\& a<0xf0008400; bool nic=network.bus(t,bus,c,a); card.tick(t,bus \&\& !nic,c,a);/
s/if(log.find("Kernel panic")/if(log.find("SD startup stopped")!=std::string::npos)return 6; if(log.find("Kernel panic")/' ../boot43/tuned/boot.cpp >boot.cpp
python3 ../../kernel/net/inject53.py
verilator --cc --build -j 1 --Mdir netobj --prefix Vnet --top-module net_window ../../rtl/net_{window,port}.sv -Wall >net.log 2>&1
src=(../fit4/gateware/Vex*.v)
test -e ../boot43/tuned/cardobj/Vcard__ALL.a
verilator --cc --exe --build -j 1 -Wno-fatal --top-module "$(basename "${src[0]}" .v)" --prefix Vcpu -CFLAGS "-std=gnu++20 -I.. -I../../boot43/tuned/cardobj -I../netobj -I../../../sim" -LDFLAGS "../../boot43/tuned/cardobj/Vcard__ALL.a ../netobj/Vnet__ALL.a" "${src[0]}" ../cpu/pythondata_cpu_vexriscv_smp/verilog/Ram_1w_1rs_Generic.v boot.cpp >compile.log 2>&1
