#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
prim=${GOWIN_EDA:-/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA}/IDE/simlib/gw2a/prim_sim.v
net=.work/fixed-${1:-3}/gateware/impl/gwsynthesis/project.vg
mkdir -p .work/chip
python3 tools/preload_net.py "$net"
iverilog -g2012 -s chip_tb -o .work/chip/test .work/chip/sim.vg "$prim" sim/chip_tb.sv >.work/chip/compile.log 2>&1
cd .work/chip
vvp -n -l chip.log test ${2:-}
grep -q "PASS OpenSBI banner and handler retirement" chip.log
if [[ ${2:-} == +linux ]]; then grep -q "PASS past Initmem" chip.log; fi
