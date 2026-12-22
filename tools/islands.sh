#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
v=.work/platform/fabric/video
# Verilator rejects the nested constant cast. N=6144 at 48 kHz.
mkdir -p .work/packets
cp "$v"/hdmi/*.sv .work/packets/
sed -i '' "s/VIDEO_RATE \* int'(N)/VIDEO_RATE * 6144/" .work/packets/audio_clock_regeneration_packet.sv
verilator --binary --timing -Wno-fatal --top-module islands -j 4 --Mdir .work/islands rtl/diagnostic.v "$v/gw_hdmi_tx.sv"  .work/packets/*.sv sim/islands_tb.sv >.work/islands.log 2>&1
.work/islands/Vislands
