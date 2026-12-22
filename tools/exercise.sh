#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
d=.work/exercise
mkdir -p "$d"
cross=${CROSS_COMPILE:-$HOME/bouffalo/toolchain_gcc_t-head_macos/bin/riscv64-unknown-elf-}
"${cross}gcc" -march=rv32ima -mabi=ilp32 -nostdlib -Wl,-Ttext=0x10074 -o "$d/test.elf" boot/exercise.S
"${cross}objcopy" -j .text -O binary "$d/test.elf" "$d/code"
python3 tools/exercise.py
cd "$d"
cp ../first-boot/probe.dtb ../opensbi.bin.tangnano20k .
sed 's/rx="cat .*;/rx="clear; check\\r";/;s/PASS-linux/..64K OK/;s/t<200000000/t<500000000/' ../../sim/boot.cpp >boot.cpp
src=(../fit4/gateware/Vex*.v)
verilator --cc --exe --build -j 4 -Wno-fatal --top-module "$(basename "${src[0]}" .v)" --prefix Vcpu -CFLAGS "-std=c++20" "${src[0]}" ../cpu/pythondata_cpu_vexriscv_smp/verilog/Ram_1w_1rs_Generic.v boot.cpp >compile.log 2>&1
obj_dir/Vcpu >boot.log 2>stats.log
