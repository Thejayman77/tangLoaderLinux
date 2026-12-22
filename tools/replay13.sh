#!/bin/bash
set -eu
cd "$(dirname "$0")/../.work"
mkdir -p replay13
cd replay13
cp ../fast-shadow-4/{fast.v,sim.vg,preload.hex} .
verilator --binary -DWATCH_TEST -I../../sim --timing -j 4 -Wno-fatal --top-module chip_tb sim.vg fast.v ../../sim/chip_tb.sv >build.log 2>&1
obj_dir/Vchip_tb +linux +flip +observed >replay.log 2>&1
mv mapped.trace one.trace
obj_dir/Vchip_tb +linux +flip +observed +both >both.log 2>&1
