#!/bin/bash
# Isolated output. Never overwrite a previously verified package.
set -eo pipefail
umask 077
cd "$(dirname "$0")/../../.."
profile=${1:-v2}
case "$profile" in rc97) version=linux-rc97 ;; cp101) version=linux-rc101 ;; v2) version=tangloader-v2.0.0 ;; *) exit 2 ;; esac
out=${2:-.work/v2-$profile}
python3 -B controller/release/v2/stage.py "$out" --profile "$profile"
cd "$out"
source "${IDF_PATH:-$HOME/.espressif/v6.0.2/esp-idf}/export.sh" >idf.log 2>&1
idf.py -D CMAKE_JOB_POOLS=compile_pool=2 -D CMAKE_JOB_POOL_COMPILE=compile_pool -D IDF_TARGET=esp32s3 -D PROJECT_VER="$version" build >build.log 2>&1 || {
    grep -E 'error:|undefined reference' build.log | head -10
    tail -6 build.log
    exit 1
}
grep 'tangloader.bin binary size' build.log
