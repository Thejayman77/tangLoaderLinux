#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
size=${1:?ROM KiB}
[[ "$size" == 4 || "$size" == 64 ]] || exit 2
.work/env/bin/python tools/fit.py "$size" > ".work/gen$size.log" 2>&1
cd ".work/fit$size/gateware"
IDE=${GOWIN_EDA:-/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA}/IDE
export DYLD_LIBRARY_PATH="$IDE/lib" DYLD_FRAMEWORK_PATH="$IDE/lib"
"$IDE/bin/gw_sh" run.tcl > route.log 2>&1
