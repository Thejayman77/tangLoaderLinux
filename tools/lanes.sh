#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
mkdir -p .work/lanes
cross=${CROSS_COMPILE:-$HOME/bouffalo/toolchain_gcc_t-head_macos/bin/riscv64-unknown-elf-}
d=.work/lanes
echo 'SECTIONS { . = 0x407c0000; .text : { *(.start) *(.text*) *(.rodata*) } }' >$d/test.ld
"${cross}gcc" -Os -march=rv32ima -mabi=ilp32 -nostdlib -ffreestanding -T$d/test.ld boot/lanes.c -o $d/test.elf
"${cross}objcopy" -O binary $d/test.elf $d/test.bin
"${cross}objdump" -d $d/test.elf >$d/test.asm
PYTHONPATH=tools python3 - <<'PY'
from bundle import bundle,Path
import struct
d=Path('.work/lanes')
s=(d/'test.bin').read_bytes()
assert len(s)<0x10000 and len(s)%4==0
(d/'lanes.tlx').write_bytes(bundle(bytes(4),bytes(4),s))
(d/'preload.hex').write_text('@1f0000\n'+''.join('%08x\n'%w for w, in struct.iter_unpack('<I',s)))
PY
