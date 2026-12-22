#!/bin/bash
# Require a fresh capture before the Linux launch. Archive the actual tested pair with the capture.
set -eu
if [ "$#" != 3 ]; then
    echo 'usage: bash tools/lanes_gate.sh loaded.tlc lanes.tlx live/report.bin' >&2
    exit 2
fi
shasum -a 256 "$1" "$2" "$3"
python3 "$(dirname "$0")/lanes_check.py" "$3" --split
