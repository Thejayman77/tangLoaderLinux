#!/bin/bash
set -eu
name=${1:-boot42}
d=.work/$name/gateware
mkdir -p "$d"
src=.work/session40-anchor/gateware
cp "$src"/*.{v,init,sdc,cst} "$d/"
sed 's/session40-anchor/boot42/g;s@add_file ../../../rtl/boot_stream.v@add_file ../../../rtl/boot_sha.v\
add_file ../../../rtl/boot_stream.v@' "$src/combined.tcl" >"$d/combined.tcl"
echo '`define TL_BOOT_SHA 1' >>"$d/defines.v"
if [ "$name" = boot43 ] || [ "$name" = lite43 ]; then
    echo '`define TL_FAST_READ 1' >>"$d/defines.v"
    sed -i '' "s@/boot42/@/$name/@g" "$d/combined.tcl"
fi
if [ "$name" != boot42 ] && [ "$name" != boot43 ]; then
    # Omit the CP9 snapshot and memory inspector. Keep the retirement history.
    sed -i '' "s@/boot42/@/$name/@g" "$d/combined.tcl"
    sed -i '' "s/\.inspect(inspect)/.inspect(1'b0)/;s/\.trace_byte(trace_byte)/.trace_byte()/;s/ca\[6\] ? trace_byte/ca[6] ? 8'd0/" "$d/top.v"
fi
cd "$d"
IDE=${GOWIN_EDA:-/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA}/IDE
export DYLD_LIBRARY_PATH="$IDE/lib" DYLD_FRAMEWORK_PATH="$IDE/lib"
"$IDE/bin/gw_sh" combined.tcl >route.log 2>&1
python3 ../../../tools/check_route.py impl/pnr/project.tr
python3 ../../../tools/check_capture.py impl
