#!/bin/bash
# Reuse the configured, checksum-verified Dropbear tree without relinking SSH.
set -eo pipefail
cd "$(dirname "$0")/../.."
source userland/env.sh
set -u
if ! test -f .work/ssh/dropbear-2026.95/Makefile; then bash userland/ssh/build.sh; fi
cd .work/ssh/dropbear-2026.95
export CPPFLAGS='-DDROPBEAR_PATH_SSH_PROGRAM=\"/usr/tl59/dbclient\"'
make -j4 PROGRAMS=scp OBJ_DIR=./obj-scp scp >../scp.log 2>&1 || { tail -20 ../scp.log; exit 1; }
"$STRIP" -o ../scp scp
cd ..
file scp
strings scp | grep -Fx /usr/tl59/dbclient
wc -c scp
shasum -a 256 scp
