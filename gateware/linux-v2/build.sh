#!/bin/bash
# Build core/Linux.tlc from this tree. Needs Gowin V1.9.12.04 and a tangLoader
# checkout (for tools/fs2core.py): TANGLOADER=/path/to/tangLoader bash build.sh
set -euo pipefail
cd "$(dirname "$0")"
tree=$(pwd -P)
sed "s#@TREE@#$tree#" project/defines.v.in > project/defines.v
IDE=${GOWIN_EDA:-/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA}/IDE
export DYLD_LIBRARY_PATH="$IDE/lib" DYLD_FRAMEWORK_PATH="$IDE/lib"
rm -rf impl
"$IDE/bin/gw_sh" combined.tcl > route.log 2>&1 || { grep -n ERROR route.log | head; exit 1; }
if grep -q "Cannot open file" route.log; then grep "Cannot open file" route.log; exit 1; fi
python3 "${TANGLOADER:-$HOME/gen_dev/tangLoader}/tools/fs2core.py" impl/pnr/project.fs --name 'Linux SD' -o Linux.tlc
shasum -a 256 Linux.tlc
