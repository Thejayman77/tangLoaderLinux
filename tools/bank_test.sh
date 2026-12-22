#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
prim=${GOWIN_EDA:-/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA}/IDE/simlib/gw2a/prim_sim.v
net=${1:-.work/trap-1/gateware/impl/gwsynthesis/project.vg}
{
    echo '`timescale 1ns/1ps'
    echo 'module GSR; wire GSRO=1; endmodule'
    sed -n '/^primitive mux2 /,/^endprimitive/p' "$prim"
    awk '/^module (SDPB|LUT2|MUX16|MUX8|MUX4|MUX2|LUT4|GND|VCC|DFFE) *\(/{p=1} p{print} /^endmodule/{p=0}' "$prim"
    sed -n '/^module Ram_1w_1rs (/,/^endmodule/p' "$net"
    if grep -q '^input stage0_dataColisions_0_4;' "$net" && grep -q 'LUT2 ram_block_s28 (' "$net"; then
        echo '`define CP8_BANK'
    fi
    cat sim/bank_tb.sv
} >.work/bank.vendor.v
iverilog -g2012 -s GSR -s bank_tb -o .work/bank.vendor .work/bank.vendor.v
vvp .work/bank.vendor
