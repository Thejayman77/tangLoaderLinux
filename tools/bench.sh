#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.work"
case "$1" in scrubbed|bypass|stock|stream) ;; *) exit 2;; esac
root=$PWD
dir=$root/$1
cross=${CROSS_COMPILE:-$HOME/bouffalo/toolchain_gcc_t-head_macos/bin/riscv64-unknown-elf-}
shasum -a 256 -c ../tools/reference.sha256
folder="${BENCH_DIR:-bench-$1-${2:-cold}}"
mkdir -p "$folder"
cd "$folder"
../env/bin/python ../../tools/map.py "$dir/csr.csv"
cp "$dir/gateware/"*.init .
rom=../../sim/preload.c
extra=()
if [[ "$1" == stream ]]; then
    rom=../../boot/stream.c
    ../env/bin/python ../../tools/bundle.py
    extra=(-DSTREAM -CFLAGS -DSTREAM ../../rtl/guest_reset.v ../../rtl/boot_stream.v)
fi
lib=$root/litex/litex/soc
echo 'SECTIONS { . = 0; .text : { *(.start) *(.text*) *(.rodata*) } }' > rom.ld
"${cross}gcc" ${ROM_FLAGS:-} -Os -march=rv32ima -mabi=ilp32 -nostdlib -ffreestanding -Trom.ld -I"$dir/software/include" -I"$lib/cores/cpu/vexriscv_smp" -I"$lib/software/include" "$rom" -o rom.elf
"${cross}objcopy" -O binary rom.elf rom.bin
python3 - <<'PY'
from pathlib import Path
import struct
b=Path("rom.bin").read_bytes()
assert len(b)<=4096
Path("sipeed_tang_nano_20k_rom.init").write_text(''.join('%08x\n'%w for w, in struct.iter_unpack('<I',b.ljust(4096,b'\0'))))
PY
if grep -q '__main___probe_port_rdata_valid;' "$dir/gateware/sipeed_tang_nano_20k.v"; then
    extra+=(-DPREFIXED)
elif grep -q "soc_probe_port_rdata_valid;" "$dir/gateware/sipeed_tang_nano_20k.v"; then
    extra+=(-DSOC_PREFIX)
fi
verilator ${SIM_FLAGS:-} "${extra[@]}" --cc --exe --build -j 4 -Wno-fatal -CFLAGS "-std=c++20" -I../../sim --top-module bench "$dir/gateware/"*.v ../cpu/pythondata_cpu_vexriscv_smp/verilog/Ram_1w_1rs_Generic.v ../../rtl/sdr_bit.v ../../sim/inputs.v ../../rtl/diagnostic.v ../../sim/pins.sv ../../sim/bench.cpp > compile.log 2>&1
if [[ ${2:-} == compile ]]; then exit 0; fi
obj_dir/Vbench "${2:-cold}" > boot.log 2> stats.log
