#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
prim=${GOWIN_EDA:-/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA}/IDE/simlib/gw2a/prim_sim.v
iverilog -g2012 -s shadow_tb -o .work/shadow_tb "$prim" rtl/shadow.v sim/shadow_tb.sv
vvp .work/shadow_tb
