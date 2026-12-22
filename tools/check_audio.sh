#!/bin/bash
set -eu
cd "$(dirname "$0")/../.work"
mkdir -p audio/check
cd audio/check
cp ../../stream/gateware/{*.init,defines.v,top.v} .
cp -R ../../platform/fabric/video .
sed -i '' "s/^localparam bit \\[19:0\\] N = .*/localparam bit [19:0] N = 20'd6144;/" video/hdmi/audio_clock_regeneration_packet.sv
grep "N = 20'd6144;" video/hdmi/audio_clock_regeneration_packet.sv
sed 's|^source .*hdmi_audio.tcl|source video/hdmi_audio.tcl|; s/^run all/run syn/' ../../stream/gateware/combined.tcl >check.tcl
IDE=${GOWIN_EDA:-/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA}/IDE
export DYLD_LIBRARY_PATH="$IDE/lib" DYLD_FRAMEWORK_PATH="$IDE/lib"
"$IDE/bin/gw_sh" check.tcl >check.log 2>&1
for name in routed fixed; do
    prefix=.
    if [[ $name == routed ]]; then prefix=../../stream/gateware; fi
    sed '/^\/\//d' "$prefix/impl/gwsynthesis/project.vg" >"$name.net"
done
cmp routed.net fixed.net
shasum -a 256 routed.net fixed.net
