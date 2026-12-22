#!/bin/bash
# No hardware. Test CA exists only on the private QEMU disk.
set -euo pipefail
d=.work/virt47
e=$PWD/.work/native/e2fsprogs/1.47.4
mkdir -p "$d"
if [ ! -f "$d/ca.crt" ]; then
 (cd "$d"
 openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -subj /CN=OfflineTestCA -days 10 -keyout ca.key -out ca.crt -addext basicConstraints=critical,CA:TRUE -addext keyUsage=critical,keyCertSign
 openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -subj /CN=good.test -keyout leaf.key -out leaf.req
 printf 'subjectAltName=DNS:good.test\nbasicConstraints=CA:FALSE\nkeyUsage=digitalSignature\nextendedKeyUsage=serverAuth\n' >leaf.ext
 openssl x509 -req -in leaf.req -CA ca.crt -CAkey ca.key -CAcreateserial -days 2 -extfile leaf.ext -out leaf.crt)
fi
python3 userland/tls/roots.py "$d/ca.crt" "$d/testroots"
if [ ! -d "$d/tree" ];then cp -R .work/root41/tree "$d/";fi
cp .work/net47/net47.pkg "$d/tree/root/"
if [ "${TEST_BAD:-0}" = 1 ]; then
 python3 - "$d/tree/root/net47.pkg" <<'BAD'
import sys
with open(sys.argv[1],'r+b') as f:
    first=f.read(1)[0]
    f.seek(0)
    f.write(bytes([first^1]))
BAD
fi
if [ "${TEST48:-0}" = 1 ];then
 cp .work/net48/https "$d/tree/root/https48"
else
 rm -f "$d/tree/root/https48"
fi
cp "$d/testroots" "$d/tree/root/"
echo '10.0.2.100 good.test wrong.test' >"$d/tree/etc/hosts"
export DYLD_LIBRARY_PATH="$e/lib:/opt/homebrew/opt/gettext/lib"
export MKE2FS_CONFIG=/dev/null
mkfile -n 128m "$d/test.img"
"$e/sbin/mke2fs" -q -F -t ext4 -O has_journal,extent,filetype -b4096 -d "$d/tree" "$d/test.img"
unset DYLD_LIBRARY_PATH
python3 kernel/net/test47.py
