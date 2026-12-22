#!/bin/bash
set -euo pipefail
net="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
cd "$(dirname "$0")/.."
prim=${GOWIN_EDA:-/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA}/IDE/simlib/gw2a/prim_sim.v
python3 tools/check_ram.py "$net"
{
    echo '`timescale 1ns/1ps'
    sed -n '/^module Ram_1w_1rs (/,/^endmodule/p' "$net"
    sed 's/module Ram_1w_1rs/module gold_ram/' .work/cpu/pythondata_cpu_vexriscv_smp/verilog/Ram_1w_1rs_Generic.v
    ports=$(sed -n '/^module Ram_1w_1rs (/,/^endmodule/p' "$net" | grep '^input ')
    if grep -q '^input stage0_dataColisions_0_[56];' <<<"$ports"; then
        echo '`define COMPACT'
        if grep -q '^input when_DataCache_l664_5;' <<<"$ports"; then
            python3 tools/l1_read.py "$net" --split
            echo '`define SPLIT_READ'
        else
            python3 tools/l1_read.py "$net"
        fi
    fi
    cat sim/l1_tb.sv
} >.work/l1.vendor.v
iverilog -g2012 -s l1_tb -o .work/l1.vendor "$prim" .work/l1.vendor.v
vvp .work/l1.vendor
python3 tools/async_ram.py --gate "$net"
python3 tools/sram_test.py "$net"
python3 tools/rf_test.py "$net"
