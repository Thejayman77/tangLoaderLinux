#!/bin/bash
set -eu
source userland/env.sh
libgcc=$("${cross}gcc" -march=rv32im -mabi=ilp32 -print-libgcc-file-name)
cd "$base/src/musl-1.2.5"
CC="${cross}gcc -march=rv32ima -mabi=ilp32 -Os" CROSS_COMPILE="$cross" LIBCC="$libgcc" ./configure --target=riscv32-linux-musl --prefix="$sys" --disable-shared --disable-wrapper --disable-warnings
make -j6 && make install
