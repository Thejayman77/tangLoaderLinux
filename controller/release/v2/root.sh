#!/bin/bash
set -eo pipefail
cd "$(dirname "$0")/../../.."
export TL_ROOT_BUILD=distro92
d=.work/distro92
mkdir -p "$d" evidence/v2prep
test ! -e "$d/tree"
python3 userland/distro/tree.py > "$d/base.log"
python3 controller/release/v2/root.py
bash kernel/root/format.sh > "$d/fs.log" 2>&1
python3 kernel/root/pack.py
