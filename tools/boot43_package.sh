#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
d=".work/${1:-boot43}/gateware"
python3 tools/check_route.py "$d/impl/pnr/project.tr"
python3 tools/check_capture.py "$d/impl"
python3 tools/check_ram.py "$d/impl/gwsynthesis/project.vg"|tail -1
iverilog -g2012 -i -s session_top_tb -o "$d/top_test" "$d/defines.v" "$d/top.v" rtl/{boot_sha,boot_stream,diagnostic,guest_reset}.v rtl/card_{identity,session,mailbox,setup,port,ro}.sv sim/session_top_tb.sv
vvp "$d/top_test"
python3 ../gen_dev/tangLoader/tools/fs2core.py "$d/impl/pnr/project.fs" --name "Linux SD" -o .work/boot43/linux.tlc
bash tools/speed43_s3.sh >evidence/boot43/idf.log 2>&1
shasum -a 256 .work/boot43/linux.tlc .work/linux43-s3/build/tangloader.bin .work/boot42/linux.tlc .work/linux42-s3/build/tangloader.bin
