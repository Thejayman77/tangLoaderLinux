#!/bin/bash
set -eu
cd "$(dirname "$0")/../.work"
shasum -a 256 -c ../tools/reference.sha256
env/bin/python ../tools/map.py
src=(fit4/gateware/Vex*.v)
name=$(basename "${src[0]}" .v)
verilator --cc --exe --build -j 4 -Wno-fatal --top-module "$name" --prefix Vcpu -CFLAGS "-std=c++20" "${src[0]}" cpu/pythondata_cpu_vexriscv_smp/verilog/Ram_1w_1rs_Generic.v ../sim/boot.cpp > compile.log 2>&1
obj_dir/Vcpu
