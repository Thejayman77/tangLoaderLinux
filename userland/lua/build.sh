#!/bin/bash
# Native tangUX RV32IMA interpreter, static musl. No kernel or FPGA work.
set -euo pipefail
cd "$(dirname "$0")/../.."
cc="$PWD/.work/userland/bin/rv32-gcc"
test -x "$cc"
mkdir -p .work/lua
cd .work/lua
version=lua-5.5.1
archive="$version.tar.gz"
sha=1c4b4068d67061f2a2231ad2b5422e77acea1487ea9890f6320af614f4373dce
if ! test -f "$archive"; then
    curl -fsSL "https://www.lua.org/ftp/$archive" -o "$archive.part"
    mv "$archive.part" "$archive"
fi
echo "$sha  $archive" | shasum -a 256 -c -
tar xzf "$archive"
cd "$version/src"
sources=()
for file in l*.c; do
    if [[ "$file" != luac.c ]]; then sources+=("$file"); fi
done
"$cc" -std=gnu11 -DLUA_USE_POSIX -Wall -s "${sources[@]}" -o ../../lua.new
sed -n '/^\* Copyright (C) 1994-/,/^\*\*\*\*\*/p' lua.h >../../LICENSE.lua
test -s ../../LICENSE.lua
cd ../..
mv lua.new lua
file lua
wc -c lua
shasum -a 256 lua
