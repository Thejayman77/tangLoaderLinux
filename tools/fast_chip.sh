#!/bin/bash
set -eu
cd "$(dirname "$0")/../.work"
mode=${1:-fixed-3}
extra=(--binary)
if [[ $mode == term-* || $mode == card-* || $mode == session[34][0679]-* ]]; then extra+=(-DTERM_TEST -I../../sim); fi
if [[ $mode == card-* || $mode == session[34][0679]-* ]]; then extra+=(-DCARD_TEST); fi
if [[ $mode == bytes-* ]]; then extra+=(-DBYTE_TEST); fi
if [[ $mode == shadow-* || $mode == bytes-* ]]; then extra+=(-DWATCH_TEST -I../../sim); fi
if [[ $mode == history-* ]]; then extra+=(-DHISTORY_TEST); fi
cd ..
python3 tools/preload_net.py ".work/$mode/gateware/impl/gwsynthesis/project.vg" ".work/fast-$mode"
cd ".work/fast-$mode"
prim=${GOWIN_EDA:-/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA}/IDE/simlib/gw2a/prim_sim.v
python3 ../../tools/fast_chip.py "$prim"
verilator "${extra[@]}" --timing -j "${SIM_JOBS:-4}" -Wno-fatal --top-module chip_tb sim.vg fast.v ../../sim/chip_tb.sv >build.log 2>&1
obj_dir/Vchip_tb +linux >run.log 2>&1
if [[ $mode == history-* ]]; then
    mv mapped.trace good.trace
    obj_dir/Vchip_tb +linux +fault >fault.log 2>&1
fi
if [[ $mode == shadow-* || $mode == bytes-* ]]; then
    mv mapped.trace good.trace
    mv events.hex good.hex
    obj_dir/Vchip_tb +linux +flip >flip.log 2>&1
    grep 'PASS frozen shadow pages' flip.log
fi
