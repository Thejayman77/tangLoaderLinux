#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
mkdir -p .work/web
.work/userland/bin/rv32-gcc -std=gnu11 -Wall -Wextra -Werror -s userland/web/web.c -o .work/web/web
file .work/web/web
wc -c .work/web/web
