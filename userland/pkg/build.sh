#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
mkdir -p .work/pkg
.work/userland/bin/rv32-gcc -std=gnu11 -Wall -Wextra -Werror -s userland/pkg/vidtest.c -o .work/pkg/vidtest
file .work/pkg/vidtest
wc -c .work/pkg/vidtest
