#!/bin/bash
set -euo pipefail
d=.work/distro59
v=$(mktemp -d "$d/virt.XXXXXX")
cp -R "$d/tree" "$v/"
(
 cd "$v"
 openssl req -x509 -newkey rsa:2048 -nodes -subj /CN=OfflineTestCA -days 10 -keyout ca.key -out ca.crt -addext basicConstraints=critical,CA:TRUE -addext keyUsage=critical,keyCertSign
 openssl req -new -newkey rsa:2048 -nodes -subj /CN=good.test -keyout leaf.key -out leaf.req
 printf 'subjectAltName=DNS:good.test\nbasicConstraints=CA:FALSE\nkeyUsage=digitalSignature\nextendedKeyUsage=serverAuth\n' >leaf.ext
 openssl x509 -req -in leaf.req -CA ca.crt -CAkey ca.key -CAcreateserial -days 2 -extfile leaf.ext -out leaf.crt
)
python3 userland/tls/roots.py "$v/ca.crt" "$v/tree/root/testroots"
echo '10.0.2.100 good.test wrong.test' >"$v/tree/etc/hosts"
e=$PWD/.work/native/e2fsprogs/1.47.4
mkfile -n 128m "$v/test.img"
DYLD_LIBRARY_PATH="$e/lib:/opt/homebrew/opt/gettext/lib" MKE2FS_CONFIG=/dev/null "$e/sbin/mke2fs" -q -F -t ext4 -O has_journal,extent,filetype -b4096 -d "$v/tree" "$v/test.img"
python3 userland/distro/virt.py "$v"
