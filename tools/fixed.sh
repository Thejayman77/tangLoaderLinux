#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
.work/env/bin/python sim/cache.py --fixed
for top in tb sweep; do
    if [[ $top == tb ]]; then file=cache_tb; else file=sweep_tb; fi
    src=(.work/fixed.v rtl/guest_reset.v "sim/$file.sv")
    iverilog -g2012 -s "$top" -o ".work/$top" "${src[@]}"
    verilator --binary --timing -j 4 -Wno-fatal --top-module "$top" --Mdir ".work/obj_$top" "${src[@]}" > ".work/$top.log" 2>&1
    for mode in icarus verilator; do
        if [[ $mode == icarus ]]; then cmd=(vvp ".work/$top"); else cmd=(".work/obj_$top/V$top"); fi
        echo "$mode $top"
        "${cmd[@]}" +fixed
        if [[ $top == tb ]]; then "${cmd[@]}" +fixed +refill; fi
    done
done
