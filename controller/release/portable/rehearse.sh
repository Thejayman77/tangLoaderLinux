#!/bin/bash
# Local files only. No OTA, raw disk access or USB device required.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../.."
stage=$(cd "${1:?pass the stage directory printed by stage.sh --portable}" && pwd -P)
case "$stage" in "$PWD"/.work/stage61.*) ;; *) echo 'Expected a local staging directory' >&2; exit 2;; esac
python3 controller/release/check.py "$stage" --binary
python3 controller/release/portable/package.py "$stage"
python3 controller/release/portable/card_test.py "$stage"
TL_SETUP_TEST="$stage" python3 userland/distro/install_test.py
echo "Passed offline rehearsal for $stage/linux-rc67-test.zip"
