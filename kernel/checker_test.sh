#!/bin/bash
set -eu
source userland/env.sh
"$CC" -s kernel/check_init.c -o .work/rw38/init
case "${1:-}" in
    normal)
        mkdir -p .work/rw38/normal
        cp .work/rw38/{init,e2fsck} .work/rw38/normal/
        python3 kernel/checker_sim.py normal
        cd .work/rw38/normal
        test -e blank.ext4 || ln -s ../blank.ext4 .
        ../obj_dir/Vcpu >normal.log 2>normal.stats
        exit 0;;
    force) python3 kernel/checker_sim.py force;;
    *) exit 2;;
esac
cd .work/rw38
verilator --cc --build -j 2 --Mdir cardobj --prefix Vcard --top-module card_session ../../rtl/card_session.sv -Wall ../../rtl/card_port.sv ../../rtl/card_ro.sv >card.log 2>&1
src=(../fit4/gateware/Vex*.v)
verilator --cc --exe --build -j 2 -Wno-fatal --top-module "$(basename "${src[0]}" .v)" --prefix Vcpu -CFLAGS "-std=c++20 -I../cardobj -I../../../sim" -LDFLAGS "../cardobj/Vcard__ALL.a" "${src[0]}" ../cpu/pythondata_cpu_vexriscv_smp/verilog/Ram_1w_1rs_Generic.v boot.cpp >compile.log 2>&1
obj_dir/Vcpu >"$1.log" 2>"$1.stats"
grep 'CHECK_OK' "$1.log"
grep released "$1.stats"
