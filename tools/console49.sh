#!/bin/bash
set -euo pipefail
python3 tools/console49.py "${1:-1}"
cd .work/console49/gateware
IDE=${GOWIN_EDA:-/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA}/IDE
export DYLD_LIBRARY_PATH="$IDE/lib" DYLD_FRAMEWORK_PATH="$IDE/lib"
"$IDE/bin/gw_sh" combined.tcl >route.log 2>&1
python3 ../../../tools/check_route.py impl/pnr/project.tr
python3 ../../../tools/check_capture.py impl
python3 ../../../tools/check_ram.py impl/gwsynthesis/project.vg |tail -1
