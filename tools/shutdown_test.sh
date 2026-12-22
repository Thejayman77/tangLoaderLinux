#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
for t in test lease_test recovery_test; do
    cc -Wall -Wextra -Werror -fsanitize=address,undefined "-DLEASE_DIR=\"$d\"" controller/shutdown/$t.c -o "$d/$t"
    "$d/$t"
done
