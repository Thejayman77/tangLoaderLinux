#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
prim=${GOWIN_EDA:-/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA}/IDE/simlib/gw2a/prim_sim.v
iverilog -g2012 -s history_tb -o .work/history_tb "$prim" rtl/history.v sim/history_tb.sv
vvp .work/history_tb
