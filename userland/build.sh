#!/bin/bash
# Run from the project root on the development Mac.
set -eu
source userland/env.sh
mkdir -p "$base/src"
fetch() {
    local archive="$base/src/${1##*/}"
    if [ ! -f "$archive" ]; then
        curl -fSL --retry 2 "$1" -o "$archive.part"
        mv "$archive.part" "$archive"
    fi
    echo "$2  $archive" | shasum -a 256 -c -
    if [ ! -d "$base/src/$3" ]; then tar -C "$base/src" -xf "$archive"; fi
}
fetch https://musl.libc.org/releases/musl-1.2.5.tar.gz a9a118bbe84d8764da0ea0d28b3ab3fae8477fc7e4085d90102b8596fc7c75e4 musl-1.2.5
fetch https://busybox.net/downloads/busybox-1.37.0.tar.bz2 3311dff32e746499f4df0d5df04d7eb396382d7e108bb9250e7b519b837043a4 busybox-1.37.0
fetch https://invisible-mirror.net/archives/ncurses/ncurses-6.5.tar.gz 136d91bc269a9a5785e5f9e980bc76ab57428f604ce3e5a5a90cebc767971cc6 ncurses-6.5
fetch https://www.nano-editor.org/dist/v8/nano-8.4.tar.xz 5ad29222bbd55624d87ea677928b3106a743114d6c6f9b41f36c97be2a8e628d nano-8.4
uv pip install --target "$base/zig" ziglang==0.14.1
for component in libc editors extra; do
    bash "userland/$component.sh" >"$base/$component.log" 2>&1 || { tail -20 "$base/$component.log"; exit 1; }
done
python3 userland/package.py
bash userland/test.sh
