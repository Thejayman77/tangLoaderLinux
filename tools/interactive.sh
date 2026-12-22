#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
python3 tools/interactive.py "$@"
variant=term
if [[ ${2:-} == --watch ]]; then variant=term-watch; fi
cd ".work/$variant-$1/gateware"
IDE=${GOWIN_EDA:-/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA}/IDE
export DYLD_LIBRARY_PATH="$IDE/lib" DYLD_FRAMEWORK_PATH="$IDE/lib"
"$IDE/bin/gw_sh" combined.tcl >route.log 2>&1
python3 ../../../tools/check_route.py impl/pnr/project.tr
python3 ../../../tools/check_capture.py impl
if [[ $variant == term-watch ]]; then (cd ../../.. && python3 tools/check_watch.py "$variant-$1" --ports); fi
bash ../../../tools/l1_test.sh impl/gwsynthesis/project.vg
