#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
mkdir -p .work/apps86
for app in center bbs; do
    .work/userland/bin/rv32-gcc -Os -s -Wall -Wextra -Werror userland/apps86/$app.c -o .work/apps86/$app
done
