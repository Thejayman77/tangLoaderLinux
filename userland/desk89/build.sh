#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
mkdir -p .work/desk89
for name in desk share; do
    .work/userland/bin/rv32-gcc -Os -Wall -Wextra -Werror -s "userland/desk89/$name.c" -o ".work/desk89/$name"
done
