#!/bin/bash
set -eu
source userland/env.sh
cmp kernel/tlcard.c .work/rw40/result/block/tlcard.c
"$CC" -DTL_MAINTENANCE -s kernel/check_init.c -o .work/rw40/init
python3 kernel/maintenance.py
cd .work/rw40
verilator --cc --build -j 2 --Mdir cardobj --prefix Vcard --top-module card_session ../../rtl/card_session.sv -Wall ../../rtl/card_port.sv ../../rtl/card_ro.sv >card.log 2>&1
src=(../fit4/gateware/Vex*.v)
verilator --cc --exe --build -j 2 -Wno-fatal --top-module "$(basename "${src[0]}" .v)" --prefix Vcpu -CFLAGS "-std=c++20 -I../cardobj -I../../../sim" -LDFLAGS "../cardobj/Vcard__ALL.a" "${src[0]}" ../cpu/pythondata_cpu_vexriscv_smp/verilog/Ram_1w_1rs_Generic.v boot.cpp >compile.log 2>&1
for mode in normal force; do
 (cd "$mode"; ../obj_dir/Vcpu >boot.log 2>boot.stats)
 grep 'mailbox 1792' "$mode/boot.stats"
 grep 'released at' "$mode/boot.stats"
done
