#!/bin/bash
set -eu
cmp kernel/tlcard.c .work/rw40/result/block/tlcard.c
TL_WRITE_SIM=1 python3 kernel/prepare.py
python3 kernel/write_sim.py
cd .work/cardwrite
verilator --cc --build -j 2 --Mdir cardobj --prefix Vcard --top-module card_session ../../rtl/card_session.sv -Wall ../../rtl/card_port.sv ../../rtl/card_ro.sv >card.log 2>&1
src=(../fit4/gateware/Vex*.v)
verilator --cc --exe --build -j 2 -Wno-fatal --top-module "$(basename "${src[0]}" .v)" --prefix Vcpu -CFLAGS "-std=c++20 -I../cardobj -I../../../sim" -LDFLAGS "../cardobj/Vcard__ALL.a" "${src[0]}" ../cpu/pythondata_cpu_vexriscv_smp/verilog/Ram_1w_1rs_Generic.v boot.cpp >compile.log 2>&1
rm -f frozen.ext2 shutdown.ext2
obj_dir/Vcpu >run.log 2>stats.log
grep '^PASS open raw disk' stats.log
grep '^PASS raw reader' stats.log
grep -F 'unsafe writer or exclusive holder (1)' run.log
grep -F 'bdev_allow_write_mounted=0' run.log
python3 - <<'PYEND'
from pathlib import Path
assert '\n262144\n200\n100\n' in Path('run.log').read_text()
print('PASS dirty_bytes and expire/writeback intervals')
PYEND
grep '^PASS saved' stats.log
bash ../../kernel/check_snapshots.sh
