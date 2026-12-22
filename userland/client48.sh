#!/bin/bash
set -euo pipefail
d=$PWD/.work/net47
src=${IDF_PATH:-$HOME/.espressif/v6.0.2/esp-idf}/components/mbedtls/mbedtls
mkdir -p "$PWD/.work/net48"
python3 userland/tls/roots.py /opt/homebrew/etc/ca-certificates/cert.pem ".work/net48/roots"
.work/userland/bin/rv32-gcc -Wall -Werror -DIDLE_SECONDS="${IDLE_SECONDS:-30}" -s -DMBEDTLS_USER_CONFIG_FILE='"config.h"' -Iuserland/tls -I"$src/include" -I"$src/tf-psa-crypto/include" -I"$src/tf-psa-crypto/drivers/builtin/include" userland/tls/https48.c -Wl,--start-group "$d"/tls/library/*.a $(find "$d"/tls/tf-psa-crypto -name '*.a') -Wl,--end-group -o ".work/net48/https"
