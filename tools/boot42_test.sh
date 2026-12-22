#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .work/boot42
verilator --cc --exe --build -j 2 -Wno-fatal -DTL_BOOT_SHA --Mdir .work/boot42/obj --top boot_stream rtl/boot_stream.v rtl/boot_sha.v "$PWD/sim/sha42.cpp"
python3 sim/sha42.py
cc -Icontroller/shutdown sim/proof42.c -o .work/boot42/proof
.work/boot42/proof
