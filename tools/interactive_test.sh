#!/bin/bash
# After interactive.sh. Use the same mapped module boundary and kernels as CP15.
set -euo pipefail
cd "$(dirname "$0")/.."
mode=term-${1:-3}
iverilog -g2012 -s terminal_tb -o .work/tt rtl/terminal.v rtl/keyboard.v sim/terminal_tb.sv
vvp .work/tt
bash tools/lanes.sh
bash tools/fast_chip.sh "$mode"
grep 'PASS past Initmem' ".work/fast-$mode/run.log"
cmp ".work/fast-$mode/mapped.trace" .work/fast-bytes-3/good.trace
python3 tools/plane_test.py ".work/fast-$mode"
mkdir -p .work/{term-io,term-pause,term-atomic}
(cd .work/term-io && cp "../fast-$mode/preload.hex" . &&
 "../fast-$mode/obj_dir/Vchip_tb" +linux +io >io.log 2>&1 && grep 'PASS mapped F12' io.log)
cd .work/term-pause
cp "../fast-$mode/preload.hex" .
"../fast-$mode/obj_dir/Vchip_tb" +linux +pause >run.log 2>&1
grep 'PASS five pauses' run.log
grep 'PASS past Initmem' run.log
cd ../term-atomic
cp ../lanes/preload.hex .
"../fast-$mode/obj_dir/Vchip_tb" +linux +lanes >sim.log 2>&1
python3 ../../tools/lanes_check.py uart.bin --split
python3 ../../tools/byte_ports.py ports.log
