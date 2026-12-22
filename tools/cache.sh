#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
.work/env/bin/python sim/cache.py
iverilog -g2012 -s tb -o .work/cache .work/l2.v sim/cache_tb.sv
vvp .work/cache
vvp .work/cache +refill
verilator --binary --timing -j 4 -Wno-fatal --top-module tb --Mdir .work/cache_obj .work/l2.v sim/cache_tb.sv > .work/cache_compile.log 2>&1
.work/cache_obj/Vtb
.work/cache_obj/Vtb +refill
