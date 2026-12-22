#!/bin/bash
# From the prepared development checkout, without touching the board or shared tree.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
dest=${1:-.work/release67}
[[ ! -e "$dest" ]] || { echo "Choose a new output folder."; exit 1; }
log=$(mktemp "$PWD/.work/build67.XXXXXX")
bash controller/release/stage.sh --portable | tee "$log"
stage=$(head -1 "$log")
p=controller/release/portable
python3 "$p/platform_test.py" "$stage"
bash "$p/rehearse.sh" "$stage"
python3 "$p/export.py" "$stage"
bash "$p/replay.sh" "$stage"
python3 "$p/sources.py" "$stage"
python3 "$p/gateware.py" "$stage"
python3 "$p/collect.py" "$stage" "$dest"
echo "Internal candidate saved in $dest"
