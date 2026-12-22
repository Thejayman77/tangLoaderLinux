#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
mkdir -p .work/fm
.work/userland/bin/rv32-gcc -std=gnu11 -Wall -Wextra -Werror -s userland/fm/fm.c -o .work/fm/fm
file .work/fm/fm
shasum -a 256 .work/fm/fm
