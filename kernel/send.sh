#!/bin/bash
set -eo pipefail
cd "$(dirname "$0")/.."
COPYFILE_DISABLE=1 tar --format ustar -cf - kernel .work/linux-on-litex-vexriscv/buildroot/patches/linux/6.12/0021* |dd of=.work/kernel/in.raw conv=notrunc 2>/dev/null
