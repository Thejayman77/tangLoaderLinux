#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p .work/news88
cc=.work/userland/bin/rv32-gcc
d=.work/bridge50
src=${IDF_PATH:-$HOME/.espressif/v6.0.2/esp-idf}/components/mbedtls/mbedtls
    "$cc" -DTF_PSA_CRYPTO_USER_CONFIG_FILE='"fast50.h"' -Wall -Werror -DIDLE_SECONDS="${IDLE_SECONDS:-30}" -s -DMBEDTLS_USER_CONFIG_FILE='"config.h"' -Iuserland/tls -I"$src/include" -I"$src/tf-psa-crypto/include" -I"$src/tf-psa-crypto/drivers/builtin/include" userland/news88/news.c -Wl,--start-group "$d"/tls/library/*.a $(find "$d"/tls/tf-psa-crypto -name '*.a') -Wl,--end-group -o .work/news88/news
