#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .work/rw33
verilator --lint-only -Wall --top-module card_port rtl/card_{port,ro}.sv
iverilog -g2012 -s card_write_tb -o .work/rw33/test rtl/card_{port,ro,setup}.sv sim/card_write_tb.sv
vvp .work/rw33/test
if [[ ${1:-} == --full ]]; then
  verilator --binary -j 2 --timing -DREAL_WAIT --top-module card_write_tb \
    -Wno-WIDTHTRUNC -Wno-WIDTHEXPAND -Wno-PINMISSING -Wno-TIMESCALEMOD \
    --Mdir .work/rw33/full rtl/card_{port,ro,setup}.sv sim/card_write_tb.sv >.work/rw33/verilate.log 2>&1
  .work/rw33/full/Vcard_write_tb
fi
