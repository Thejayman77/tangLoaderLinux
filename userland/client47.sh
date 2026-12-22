#!/bin/bash
set -euo pipefail
d=$PWD/.work/net47
src=${IDF_PATH:-$HOME/.espressif/v6.0.2/esp-idf}/components/mbedtls/mbedtls
python3 userland/tls/roots.py /opt/homebrew/etc/ca-certificates/cert.pem "$d/roots"
.work/userland/bin/rv32-gcc -Wall -Werror -s -DMBEDTLS_USER_CONFIG_FILE='"config.h"' -Iuserland/tls -I"$src/include" -I"$src/tf-psa-crypto/include" -I"$src/tf-psa-crypto/drivers/builtin/include" userland/tls/https.c -Wl,--start-group "$d"/tls/library/*.a $(find "$d"/tls/tf-psa-crypto -name '*.a') -Wl,--end-group -o "$d/https"
