#!/bin/bash
# Use existing guest inputs and disposable local homes only.
set -euo pipefail
cd "$(dirname "$0")/../../.."
v=controller/release/v2
python3 -B "$v/upgrade/build.py"
(cd .work/release99 && sha256sum -c SHA256SUMS)
python3 -B "$v/upgrade/test.py"
python3 -B "$v/upgrade/identity.py"
.work/ssh/host/bin/python -B "$v/pair/test.py"
python3 -B "$v/verify.py" .work/release97
