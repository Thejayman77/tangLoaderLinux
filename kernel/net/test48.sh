#!/bin/bash
# Use a short timeout only on the private test disk. Rebuild for normal use.
set -euo pipefail
mkdir -p evidence/net48
IDLE_SECONDS=2 bash userland/client48.sh
TEST48=1 bash kernel/net/test47.sh >evidence/net48/guest.log 2>&1
grep -E 'TLSv1.3 verified|timed out while reading HTTP body|No such file' evidence/net48/guest.log
IDLE_SECONDS=30 bash userland/client48.sh
shasum -a 256 .work/net48/https | tee evidence/net48/client.sha256
