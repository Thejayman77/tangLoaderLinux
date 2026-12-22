#!/bin/bash
set -eu
cd "$(dirname "$0")/../.work"
target="fixed-$1/gateware"
mkdir -p "$target"
cp stream/gateware/{*.init,defines.v,top.v} "$target/"
sed "s/^run all/set_option -place_option $1\\
run all/" stream/gateware/combined.tcl >"$target/combined.tcl"
cd "$target"
IDE=${GOWIN_EDA:-/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA}/IDE
export DYLD_LIBRARY_PATH="$IDE/lib" DYLD_FRAMEWORK_PATH="$IDE/lib"
"$IDE/bin/gw_sh" combined.tcl >route.log 2>&1
python3 ../../../tools/check_route.py impl/pnr/project.tr
python3 ../../../tools/check_capture.py impl
bash ../../../tools/l1_test.sh impl/gwsynthesis/project.vg
bash ../../../tools/chip.sh "$1"
