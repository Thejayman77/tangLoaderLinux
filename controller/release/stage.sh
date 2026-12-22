#!/bin/bash
# Offline only. Never use the working loader tree as an output directory.
set -eo pipefail
umask 077
case "${1:-}" in
    ""|--build|--upgrade|--setup|--preview|--portable) ;;
    *) echo "usage: $0 [--build|--upgrade|--setup|--preview|--portable]" >&2; exit 2 ;;
esac
cd "$(dirname "$0")/../.."
mkdir -p .work
out=$(mktemp -d "$PWD/.work/stage61.XXXXXX")
echo "$out"
python3 -B controller/release/loader_source.py rc67 "$out"
git init -q "$out"
git -C "$out" apply --check "$PWD/controller/release/linux.patch"
git -C "$out" apply "$PWD/controller/release/linux.patch"
git -C "$out" apply "$PWD/controller/release/upgrade.patch"
version=linux-stage61
if [[ ${1:-} == --setup || ${1:-} == --preview || ${1:-} == --portable ]]; then
    version=linux-setup64
    git -C "$out" apply "$PWD/controller/release/setup.patch"
    git -C "$out" apply "$PWD/controller/release/retry.patch"
    cp controller/release/setup/linux_setup.h "$out/main/"
    python3 controller/release/setup/test.py "$out"
    python3 controller/release/setup/tv.py "$out"
fi
if [[ ${1:-} == --preview || ${1:-} == --portable ]]; then
    version=linux-preview65
    layout=controller/release/layout
    python3 "$layout/integrate.py" "$out"
    cc -std=gnu11 -Wall -Werror -fsanitize=address,undefined -I"$out/main" \
        "$layout/test.c" "$out/main/sdplan.c" -o "$out/test65"
    "$out/test65" > "$out/reports65"
    node "$layout/panel-test.js" "$out"
fi
if [[ ${1:-} == --upgrade ]]; then
    python3 controller/release/upgrade.py "$out"
fi
if [[ ${1:-} == --portable ]]; then
    version=linux-rc67
    python3 controller/release/portable/integrate.py "$out"
    python3 controller/release/portable/test.py "$out"
fi
python3 controller/release/check.py "$out"
if [[ -n ${1:-} && ${SOURCE_ONLY:-0} != 1 ]]; then
    (
        cd "$out"
        source "${IDF_PATH:-$HOME/.espressif/v6.0.2/esp-idf}/export.sh"
        idf.py -D CMAKE_JOB_POOLS=compile_pool=2 -D CMAKE_JOB_POOL_COMPILE=compile_pool -D IDF_TARGET=esp32s3 -D PROJECT_VER="$version" build
    )
    python3 controller/release/check.py "$out" --binary
fi
