#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
prim=${GOWIN_EDA:-/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA}/IDE/simlib/gw2a/prim_sim.v
{
    echo '`timescale 1ns/1ps'
    echo "module GSR; wire GSRO=1; endmodule"
    sed -n -e '/^module IDDR(/,/^endmodule/p' -e '/^module IODELAY (/,/^endmodule/p' -e '/^module IOBUF (/,/^endmodule/p' "$prim"
} > .work/inputs.vendor.v
for period in 17.361111 20.833333; do
  for delay in 3.0 4.0 5.0; do
    iverilog -g2012 -s GSR -s window -Pwindow.PERIOD="$period" -Pwindow.DELAY="$delay" -o .work/vendor-window .work/inputs.vendor.v rtl/sdr_bit.v .work/platform/fabric/sdram/sim/sdram_model.v sim/window_tb.sv
    vvp .work/vendor-window
  done
done
