#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
stub=.work/extent-host
mkdir -p "$stub"
printf '#define MALLOC_CAP_SPIRAM 1\n#define heap_caps_malloc(n,t) malloc(n)\n' >"$stub/esp_heap_caps.h"
printf 'int64_t esp_timer_get_time(void);\n' >"$stub/esp_timer.h"
python3 - >"$stub/vectors.h" <<'PY'
from binascii import crc_hqx
def reg(name,data,flip=0):
    b=bytes.fromhex(data)
    assert len(b)==15
    x=int.from_bytes(b,'big')<<7
    while x>=128: x^=0x89<<(x.bit_length()-8)
    b+=bytes([(x<<1|1)^flip])
    b+=crc_hqx(b,0).to_bytes(2,'big')
    print('static const unsigned char '+name+'[]={'+','.join(map(str,b))+'};')
reg('csd','400000000000000003ff0000000000')
reg('cid','0353445445535430101234567801ab')
reg('other','0353445445535430101234567901ab')
reg('wrong7','0353445445535430101234567801ab',2)
PY
main=${1:-.work/extent-s3}/main
for file in extent.c extent.h extent_sd.inc extent_trial.inc extent_file.inc;do
    cmp "controller/extent/$file" "$main/$file"
done
for test in fat transport;do
    cc -std=c11 -Wall -Wextra -Wno-unused-parameter -Werror -fsanitize=address,undefined -fno-sanitize-recover=all \
       -I"$stub" -I"$main" "$main/extent.c" "controller/extent/${test}_test.c" -o "$stub/$test"
    "$stub/$test"
done
