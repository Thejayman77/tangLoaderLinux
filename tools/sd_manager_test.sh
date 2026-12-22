#!/bin/bash
set -eo pipefail
cd "$(dirname "$0")/../controller/partitions"
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
touch "$d/ops.h" "$d/esp_timer.h"
cc -std=c11 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all -I"$d" -DJOURNAL_ROOT=\".\" test.c sdplan.c recovery.c metadata.c journal.c -o "$d/test"
(cd "$d" && ./test)
python3 ../../tools/tlmd_test.py "$d/sample.tlmd"
sed -n '/<script>/,/<\/script>/p' ../../.work/sd-manager/main/web/index.html | sed '/<script>/d; /<\/script>/d' | node --check
echo 'PASS integrated inline JS syntax'
node panel_test.js ../../.work/sd-manager/main/web/index.html
node tools_test.js ../../.work/sd-manager/main/web/index.html ../../.work/sd-manager-write/main/web/index.html
touch "$d/esp_random.h"
cc -std=c11 -Wall -Wextra -Werror -fsanitize=address,undefined -I"$d" -DJOURNAL_ROOT=\".\" jobs_test.c sdplan.c journal.c -o "$d/jobs"
mkdir "$d/state"
(cd "$d/state" && ../jobs)
