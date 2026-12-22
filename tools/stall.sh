#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
PYTHONPATH=tools python3 - <<'PY' >.work/stall.hex
from bundle import bundle
for b in bundle(bytes(4),bytes(4),bytes(4))+bytes(480):
    print('%02x'%b)
PY
iverilog -g2012 -s watchdog -o .work/watchdog rtl/boot_stream.v sim/watchdog_tb.sv
vvp .work/watchdog
