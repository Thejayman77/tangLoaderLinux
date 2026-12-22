#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
for period in 17.361111 20.833333; do
  for delay in 3.0 4.0 5.0; do
    iverilog -g2012 -s window -Pwindow.PERIOD="$period" -Pwindow.DELAY="$delay" -o .work/window rtl/sdr_bit.v sim/inputs.v .work/platform/fabric/sdram/sim/sdram_model.v sim/window_tb.sv
    vvp .work/window
  done
done
