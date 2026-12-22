#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.work/bench-stream-compile"
root=$PWD/../stream/gateware
verilator --cc --exe --build -j 4 -Wno-fatal --Mdir cases -DSOC_PREFIX -DSTREAM -I../../sim --top-module bench "$root"/Vex*.v "$root/sipeed_tang_nano_20k.v" ../cpu/pythondata_cpu_vexriscv_smp/verilog/Ram_1w_1rs_Generic.v ../../rtl/{diagnostic,sdr_bit,guest_reset,boot_stream}.v ../../sim/{inputs.v,pins.sv,loader_cases.cpp} > cases.log 2>&1
PYTHONPATH=../../tools python3 - <<'PY'
from bundle import bundle
from pathlib import Path
from zlib import crc32
for n in (512,513,514,515):
    Path('length'+str(n)).write_bytes(bundle(bytes(256),bytes(128),bytes(n-404)))
for name in ('zero','oversize'):Path(name).write_bytes(b'')
b=bytearray(Path('length513').read_bytes())
for name in ('truncated','gap'):Path(name).write_bytes(b)
b[366]^=1
Path('corrupt').write_bytes(b)
b[4]=0
b[0:4]=crc32(b[4:]).to_bytes(4,'little')
Path('badheader').write_bytes(b)
PY
for n in length{512,513,514,515}; do cases/Vbench "$n" 1; done
for n in zero oversize truncated gap corrupt badheader; do cases/Vbench "$n" 2; done
