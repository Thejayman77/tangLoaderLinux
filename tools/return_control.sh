#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
BENCH_DIR=bit-control-build ROM_FLAGS=-DBOOT_TRACE SIM_FLAGS='-DBOOT_TRACE -DSBI_RETURN -DRETIRE_TRACE -DSBI_BIT_CONTROL' bash tools/bench.sh stream compile
mkdir -p .work/bit-control
cp .work/handoff/{*.init,linux.tlx,preload.hex} .work/bit-control/
cd .work/bit-control
HANDOFF=1 ../bit-control-build/obj_dir/Vbench cold >boot.log 2>stats.log
grep 'fault sepc=c0108ad0 cause=13 stval=00000000' return.trace
