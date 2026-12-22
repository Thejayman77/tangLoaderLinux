#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
d=".work/session40-$1/gateware"
# Omit unrelated modules in this focused top-level simulation.
iverilog -g2012 -i -s session_top_tb -o "$d/top_test" "$d/defines.v" "$d/top.v" \
    rtl/{boot_stream,diagnostic,guest_reset}.v rtl/card_{identity,session,mailbox,setup,port,ro}.sv sim/session_top_tb.sv
vvp "$d/top_test"
