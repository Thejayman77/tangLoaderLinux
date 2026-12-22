#!/bin/bash
set -euo pipefail
d=$PWD/.work/bridge50
src=${IDF_PATH:-$HOME/.espressif/v6.0.2/esp-idf}/components/mbedtls/mbedtls
mkdir -p "$PWD/.work/bridge50"
python3 userland/tls/roots.py /opt/homebrew/etc/ca-certificates/cert.pem ".work/bridge50/roots"
.work/userland/bin/rv32-gcc -DTF_PSA_CRYPTO_USER_CONFIG_FILE='"fast50.h"' -Wall -Werror -DIDLE_SECONDS="${IDLE_SECONDS:-30}" -s -DMBEDTLS_USER_CONFIG_FILE='"config.h"' -Iuserland/tls -I"$src/include" -I"$src/tf-psa-crypto/include" -I"$src/tf-psa-crypto/drivers/builtin/include" userland/tls/https50.c -Wl,--start-group "$d"/tls/library/*.a $(find "$d"/tls/tf-psa-crypto -name '*.a') -Wl,--end-group -o "${CLIENT_OUT:-.work/bridge50/https}"
