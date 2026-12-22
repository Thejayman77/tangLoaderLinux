#!/bin/bash
# Isolated RV32 guest and test CA. The normal client uses a longer timeout.
set -euo pipefail
mkdir -p evidence/bridge50 .work/bridge50
bash userland/tls50.sh
sed 's@.work/net48/https@.work/bridge50/https@' kernel/net/test47.sh >.work/bridge50/virt.sh
IDLE_SECONDS=2 bash userland/client50.sh
TEST48=1 bash .work/bridge50/virt.sh >evidence/bridge50/virt.log 2>&1
IDLE_SECONDS=30 bash userland/client50.sh
shasum -a 256 .work/bridge50/https userland/fetch
