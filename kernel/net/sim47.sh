#!/bin/bash
set -euo pipefail
cd .work/net47
cp ../boot43/tuned/check_model.h .
sed '/#include "check_model.h"/a\
#include "net_echo.h"\
static Echo network;
s/card.tick(t,req \&\& a>=0xf0008000 \&\& a<0xf0008400,c,a);/bool bus=req \&\& a>=0xf0008000 \&\& a<0xf0008400; bool nic=network.bus(t,bus,c,a); card.tick(t,bus \&\& !nic,c,a);/
s/if(log.find("Kernel panic")/if(log.find("SD startup stopped")!=std::string::npos)return 6; if(log.find("Kernel panic")/' ../boot43/tuned/boot.cpp >boot.cpp
verilator --cc --build -j 1 --Mdir netobj --prefix Vnet --top-module net_window ../../rtl/net_{window,port}.sv -Wall >net.log 2>&1
src=(../fit4/gateware/Vex*.v)
test -e ../boot43/tuned/cardobj/Vcard__ALL.a
verilator --cc --exe --build -j 1 -Wno-fatal --top-module "$(basename "${src[0]}" .v)" --prefix Vcpu -CFLAGS "-std=c++20 -I../../boot43/tuned/cardobj -I../netobj -I../../../sim" -LDFLAGS "../../boot43/tuned/cardobj/Vcard__ALL.a ../netobj/Vnet__ALL.a" "${src[0]}" ../cpu/pythondata_cpu_vexriscv_smp/verilog/Ram_1w_1rs_Generic.v boot.cpp >compile.log 2>&1
