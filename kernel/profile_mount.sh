#!/bin/bash
set -eu
source userland/env.sh
"$CC" -s kernel/profile_sync.c -o .work/rw39/profile_sync
python3 kernel/profile_mount.py
cd .work/rw39/mount2
cp ../../rw38/check_model.h .
sed 's/return card.reads \&\& card.writes==card.checks/return card.reads==card.p.read_completed \&\& card.reads \&\& card.writes==card.p.completed \&\& card.writes==card.checks/' ../../rw38/boot.cpp >boot.cpp
verilator --cc --build -j 2 --Mdir cardobj --prefix Vcard --top-module card_session ../../../rtl/card_session.sv -Wall ../../../rtl/card_port.sv ../../../rtl/card_ro.sv >card.log 2>&1
src=(../../fit4/gateware/Vex*.v)
verilator --cc --exe --build -j 2 -Wno-fatal --top-module "$(basename "${src[0]}" .v)" --prefix Vcpu -CFLAGS "-std=c++20 -I../cardobj -I../../../../sim" -LDFLAGS "../cardobj/Vcard__ALL.a" "${src[0]}" ../../cpu/pythondata_cpu_vexriscv_smp/verilog/Ram_1w_1rs_Generic.v boot.cpp >compile.log 2>&1
obj_dir/Vcpu >mount.log 2>mount.stats
grep SYNCED mount.log
grep released mount.stats
