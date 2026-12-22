#!/bin/bash
# Reuse CP35's serializer reset locations, no changes to timing constraints.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 tools/card_place.py 1 --session >/dev/null
src=.work/session40-1/gateware
d=.work/session40-anchor/gateware
mkdir -p "$d"
cp "$src"/*.{v,init,sdc} "$d/"
cp .work/platform/fabric/menu/menu.cst "$d/session.cst"
cat >> "$d/session.cst" <<'CST'

INS_LOC "video/ser_reset_s0" R45C28[1][A];
INS_LOC "video/rst_buf_a" R45C28[1][B];
INS_LOC "video/rst_buf_b" R45C28[0][B];
INS_LOC "video/rst_buf_c" R45C28[3][B];
INS_LOC "video/rst_buf_d" R45C28[3][A];
CST
sed -e 's@session40-1/@session40-anchor/@g' -e 's@^add_file .*menu.cst$@add_file session.cst@' "$src/combined.tcl" >"$d/combined.tcl"
cd "$d"
IDE=${GOWIN_EDA:-/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA}/IDE
export DYLD_LIBRARY_PATH="$IDE/lib" DYLD_FRAMEWORK_PATH="$IDE/lib"
"$IDE/bin/gw_sh" combined.tcl >route.log 2>&1
python3 ../../../tools/check_route.py impl/pnr/project.tr
python3 ../../../tools/check_capture.py impl
