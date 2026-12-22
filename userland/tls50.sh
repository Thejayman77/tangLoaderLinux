#!/bin/bash
set -euo pipefail
source userland/env.sh
d=$PWD/.work/bridge50
src=${IDF_PATH:-$HOME/.espressif/v6.0.2/esp-idf}/components/mbedtls/mbedtls
mkdir -p "$d"
cmake -S "$src" -B "$d/tls" -G Ninja -DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR=riscv32 -DCMAKE_C_COMPILER="$CC" -DCMAKE_AR="$AR" -DCMAKE_RANLIB="$RANLIB" -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY -DGEN_FILES=OFF -DENABLE_TESTING=OFF -DENABLE_PROGRAMS=OFF -DMBEDTLS_FATAL_WARNINGS=OFF -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_FLAGS_RELEASE="-O2 -DNDEBUG" -DTF_PSA_CRYPTO_USER_CONFIG_FILE="$PWD/userland/tls/fast50.h" -DMBEDTLS_USER_CONFIG_FILE="$PWD/userland/tls/config.h" -DCMAKE_C_FLAGS="-I$PWD/userland/tls -ffile-prefix-map=$src=mbedtls -ffile-prefix-map=$PWD=. -Os -ffunction-sections -fdata-sections"
cmake --build "$d/tls" -j 2
