#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
f=.work/platform/fabric
iverilog -g2012 -s control -o .work/control .work/stream/gateware/defines.v "$f/shell/tl_shell.v" "$f/osd/tl_osd.v" rtl/diagnostic.v sim/control_tb.sv
vvp .work/control
