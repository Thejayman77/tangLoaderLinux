#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p .work/apps82
cc=.work/userland/bin/rv32-gcc
if [ "${1:-}" != irc ]; then
    for app in pulse launch; do
        "$cc" -Wall -Wextra -Werror -Os -s userland/apps82/$app.c -o .work/apps82/$app
    done
fi
d=.work/bridge50
src=${IDF_PATH:-$HOME/.espressif/v6.0.2/esp-idf}/components/mbedtls/mbedtls
for app in apps82/irc tls/https50; do
    if [ "${1:-}" = irc ] && [ "$app" != apps82/irc ]; then continue; fi
    "$cc" -DTF_PSA_CRYPTO_USER_CONFIG_FILE='"fast50.h"' -Wall -Werror -DIDLE_SECONDS="${IDLE_SECONDS:-30}" -s -DMBEDTLS_USER_CONFIG_FILE='"config.h"' -Iuserland/tls -I"$src/include" -I"$src/tf-psa-crypto/include" -I"$src/tf-psa-crypto/drivers/builtin/include" userland/$app.c -Wl,--start-group "$d"/tls/library/*.a $(find "$d"/tls/tf-psa-crypto -name '*.a') -Wl,--end-group -o .work/apps82/$(basename "$app")
done
