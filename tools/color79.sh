#!/bin/bash
# CP79 color FPGA build with the DOSPGA USB engine. Offline; does not deploy.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 tools/color79.py
cd .work/color79/gateware
IDE=${GOWIN_EDA:-/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA}/IDE
export DYLD_LIBRARY_PATH="$IDE/lib" DYLD_FRAMEWORK_PATH="$IDE/lib"
rm -rf impl
"$IDE/bin/gw_sh" combined.tcl >route.log 2>&1 || { grep -n "ERROR" route.log | head; exit 1; }
python3 ../../../tools/check_route.py impl/pnr/project.tr
python3 ../../../tools/check_capture.py impl
python3 ../../../tools/check_ram.py impl/gwsynthesis/project.vg |tail -1
grep -E "Logic  |CLS  |Register   |BSRAM  " impl/pnr/project.rpt.txt
sed -n '/Max Frequency Summary/,/No timing/p' impl/pnr/project.tr | grep -E "clk48|pclk|clk_27"
