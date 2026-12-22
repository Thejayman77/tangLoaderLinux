#!/bin/bash
# Simulation only. Keep the physical test image intact.
set -eu
cd "$(dirname "$0")/../.work"
mkdir -p exercise-controls
cd exercise-controls
cp ../exercise/{probe.dtb,opensbi.bin.tangnano20k} .
sed 's/rx="cat .*;/rx="check\\r";/;s/log.ends_with("\\nPASS-linux\\r\\n")/log.ends_with("\\nPASS\\r\\n") || log.ends_with("\\nFAIL\\r\\n")/;s/t<200000000/t<500000000/' ../../sim/boot.cpp >boot.cpp
src=(../fit4/gateware/Vex*.v)
verilator --cc --exe --build -j 4 -Wno-fatal --top-module "$(basename "${src[0]}" .v)" --prefix Vcpu -CFLAGS "-std=c++20" "${src[0]}" ../cpu/pythondata_cpu_vexriscv_smp/verilog/Ram_1w_1rs_Generic.v boot.cpp >compile.log 2>&1
python3 - <<'PY'
from pathlib import Path
from struct import pack
import subprocess
image=Path('../exercise/Image').read_bytes()
code=Path('../exercise/code').read_bytes()
assert image.count(code)==1
for mode in ['PASS','FAIL']:
    short=code.replace(pack('<I',0x25950a13),pack('<I',0x00050a13)) # deadline = start
    assert short!=code
    if mode=='FAIL':
        # Perturb only the seed used for the write pass by one bit.
        assert short.count(pack('<I',0x00090313))==1
        short=short.replace(pack('<I',0x00090313),pack('<I',0x00190313))
    Path('Image').write_bytes(image.replace(code,short))
    log=Path(mode+'.log')
    with log.open('wb') as out:subprocess.run(['obj_dir/Vcpu'],stdout=out,check=True)
    data=log.read_bytes()
    assert data.endswith(mode.encode()+b'\r\n')
    assert data.count(b'64K OK')==(32 if mode=='PASS' else 0)
    print(mode,'as expected, verified chunks',data.count(b'64K OK'),flush=True)
PY
