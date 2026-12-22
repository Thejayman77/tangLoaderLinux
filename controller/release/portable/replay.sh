#!/bin/bash
# Build only. No access to a connected unit.
set -euo pipefail
umask 077
stage=$(cd "${1:?stage folder}" && pwd -P)
temp=$(mktemp -d "$stage/replay.XXXXXX")
trap 'rm -rf "$temp"' EXIT
cd "$temp"
unzip -q "$stage/controller-source.zip"
shasum -a 256 -c SHA256SUMS > /dev/null
cd tangloader
source "${IDF_PATH:-$HOME/.espressif/v6.0.2/esp-idf}/export.sh"
idf.py -D CMAKE_JOB_POOLS=compile_pool=2 -D CMAKE_JOB_POOL_COMPILE=compile_pool -D IDF_TARGET=esp32s3 -D PROJECT_VER=linux-rc67 build
cmp sdkconfig "$stage/sdkconfig"
cmp dependencies.lock "$stage/dependencies.lock"
echo "PASS exported S3 project builds with matching sdkconfig and dependency lock"
