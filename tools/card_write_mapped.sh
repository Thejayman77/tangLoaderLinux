#!/bin/bash
# Standalone synthesis test only. Short simulation counters, no deployable image.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .work/rw33
cd .work/rw33
sed 's/WAIT_BYTES=131072, BUSY_BYTES=450000/WAIT_BYTES=8, BUSY_BYTES=12/' ../../rtl/card_port.sv >test_port.sv
cat >test.tcl <<'TCL'
set_device -name GW2AR-18C GW2AR-LV18QN88C8/I7
add_file ../../rtl/card_ro.sv
add_file test_port.sv
set_option -top_module card_port
set_option -verilog_std sysv2017
set_option -rw_check_on_ram 1
run syn
TCL
IDE=${GOWIN_EDA:-/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA}/IDE
export DYLD_LIBRARY_PATH="$IDE/lib" DYLD_FRAMEWORK_PATH="$IDE/lib"
"$IDE/bin/gw_sh" test.tcl >synth.log 2>&1
net=impl/gwsynthesis/project.vg
grep 'defparam .*ram.*\(BIT_WIDTH\|READ_MODE\)' "$net"
for attr in BIT_WIDTH_0=8 BIT_WIDTH_1=8 "READ_MODE=1'b0"; do
    grep -Fq "defparam ram_ram_0_0_s.$attr;" "$net"
done
test "$(grep -c '^  SDPB ' "$net")" -eq 1
if grep -A13 'SDPB ram_ram_0_0_s (' "$net" | grep -Eq '\.CE[AB]\((GND|VCC)\)'; then
    echo 'Unexpected constant sector buffer enable' >&2
    exit 1
fi
sed 's/card_port #(.WAIT_BYTES(8),.BUSY_BYTES(12)) dut/card_port dut/' ../../sim/card_write_tb.sv >mapped_tb.sv
iverilog -g2012 -s card_write_tb -o mapped "$IDE/simlib/gw2a/prim_sim.v" "$net" ../../rtl/card_setup.sv mapped_tb.sv
vvp mapped
