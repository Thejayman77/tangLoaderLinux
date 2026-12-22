#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
bash tools/lanes.sh
mode=${1:-bytes-3}
bash tools/fast_chip.sh "$mode"
python3 tools/check_watch.py "$mode"
mkdir -p .work/byte-test
cd .work/byte-test
cp ../lanes/preload.hex .
"../fast-$mode/obj_dir/Vchip_tb" +linux +lanes >sim.log 2>&1
python3 ../../tools/lanes_check.py uart.bin --split
python3 ../../tools/byte_ports.py ports.log
