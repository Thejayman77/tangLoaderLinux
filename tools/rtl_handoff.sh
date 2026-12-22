#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
ROM_FLAGS=-DBOOT_TRACE SIM_FLAGS='-DBOOT_TRACE -DRETIRE_TRACE' bash tools/bench.sh stream compile
mkdir -p .work/handoff
cd .work/handoff
cp ../bench-stream-compile/*.init ../first-boot/linux.tlx ../chip/preload.hex .
rom=sipeed_tang_nano_20k_rom.init
{ cat ../chip/handoff.hex; tail -n +17 "$rom"; } > new.init
mv new.init "$rom"
HANDOFF=1 ../bench-stream-compile/obj_dir/Vbench cold >boot.log 2>stats.log
grep 'past initmem' stats.log
