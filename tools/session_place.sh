#!/bin/bash
set -eu
python3 tools/card_shell.py
python3 tools/card_place.py "$1" --session
cd ".work/session40-$1/gateware"
IDE=${GOWIN_EDA:-/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA}/IDE
export DYLD_LIBRARY_PATH="$IDE/lib" DYLD_FRAMEWORK_PATH="$IDE/lib"
"$IDE/bin/gw_sh" combined.tcl >route.log 2>&1
python3 ../../../tools/check_route.py impl/pnr/project.tr
python3 ../../../tools/check_capture.py impl
