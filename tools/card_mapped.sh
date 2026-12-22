#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mode=${CARD_PREFIX:-card}-$1
bash tools/fast_chip.sh "$mode"
dir=".work/fast-$mode"
grep 'PASS past Initmem' "$dir/run.log"
cmp "$dir/mapped.trace" .work/fast-bytes-3/good.trace
python3 tools/plane_test.py "$dir"
for test in io pause atomic; do
 d="$dir/$test"
 mkdir -p "$d"
 if [[ $test == atomic ]]; then
   cp .work/lanes/preload.hex "$d/"
   (cd "$d" && ../obj_dir/Vchip_tb +linux +lanes >run.log 2>&1)
   python3 tools/lanes_check.py "$d/uart.bin" --split
   python3 tools/byte_ports.py "$d/ports.log"
 else
   cp "$dir/preload.hex" "$d/"
   (cd "$d" && ../obj_dir/Vchip_tb +linux "+$test" >run.log 2>&1)
 fi
done
grep 'PASS mapped F12' "$dir/io/run.log"
grep 'PASS five pauses' "$dir/pause/run.log"
grep 'PASS past Initmem' "$dir/pause/run.log"
