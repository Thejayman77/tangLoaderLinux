#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 tools/card_shell.py
verilator --lint-only -Wall --top-module card_ro rtl/card_ro.sv
d=.work/card-ro
sed -n '/^module GW_JTAG/,/^endmodule/p' sim/control_tb.sv >"$d/jtag.v"
iverilog -g2012 -s card_ro_tb -o "$d/test" "$d/jtag.v" "$d/tl_shell.v" rtl/card_ro.sv sim/card_ro_tb.sv
vvp "$d/test"
iverilog -g2012 -s card_setup_tb -o "$d/setup" rtl/card_{setup,ro,port}.sv sim/card_setup_tb.sv
vvp "$d/setup"
