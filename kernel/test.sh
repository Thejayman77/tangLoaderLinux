#!/bin/bash
set -eu
python3 kernel/prepare.py
cd .work/cardboot
verilator --cc --build -j 2 --Mdir cardobj --prefix Vcard --top-module card_port -Wall ../../rtl/card_port.sv ../../rtl/card_ro.sv >card.log 2>&1
src=(../fit4/gateware/Vex*.v)
verilator --cc --exe --build -j 2 -Wno-fatal --top-module "$(basename "${src[0]}" .v)" --prefix Vcpu -CFLAGS "-std=c++20 -I../cardobj -I../../../sim" -LDFLAGS "../cardobj/Vcard__ALL.a" "${src[0]}" ../cpu/pythondata_cpu_vexriscv_smp/verilog/Ram_1w_1rs_Generic.v boot.cpp >compile.log 2>&1
if [[ ${1:-} == --raw ]]; then
    TL_TAGGED=1 TL_RAW=1 TL_NATIVE=1 obj_dir/Vcpu >raw.log 2>raw.stats
    python3 ../../tools/native_compare.py raw.log --tagged
    exit 0
fi
if [[ ${1:-} == --native ]]; then
    TL_NATIVE=1 obj_dir/Vcpu >native.log 2>native.stats
    grep -Eq '16777216 +tlcard' native.log
    grep -q '^TL-CARD-OK' native.log
    grep -q '315a5931d0f93fd1f62a15d77cb234ef' native.log
    exit 0
fi
SLOW=1 obj_dir/Vcpu >slow.log 2>slow.stats &
slow=$!
FAULT=1 obj_dir/Vcpu >fault.log 2>fault.stats &
pid=$!
RETRY=1 obj_dir/Vcpu >retry.log 2>retry.stats &
retry=$!
obj_dir/Vcpu >boot.log 2>stats.log
wait "$pid"
wait "$retry"
wait "$slow"
grep -q 315a5931d0f93fd1f62a15d77cb234ef slow.log
grep -q '^7477760 wire clocks' slow.stats
grep -q 315a5931d0f93fd1f62a15d77cb234ef boot.log
grep -q 'disk offline' fault.log
grep -q '^live-' fault.log
grep -q '315a5931d0f93fd1f62a15d77cb234ef' retry.log
grep -q 'CRC on 2, retry 1' retry.log
grep -q '^81 sector requests' retry.stats
grep -q '^80 sector requests' stats.log
grep -q '^4 sector requests' fault.stats
