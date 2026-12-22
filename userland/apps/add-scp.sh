#!/bin/bash
# Upgrade the original app installation without replacing a running SSH binary.
set -euo pipefail
cd "$(dirname "$0")/../.."
hash=$(shasum -a 256 .work/ssh/scp | cut -d' ' -f1)
# Single-quote the remote script, leaving stdin available for the binary.
script=$(cat <<'REMOTE'
set -eu
umask 077
cd /usr/tl59
test -x dbclient
test -f lil/guide
test ! -e scp && test ! -L scp || exit 1
test ! -e lil/scp && test ! -L lil/scp || exit 1
tmp=$(mktemp -d /usr/tl59/lil/.scp.XXXXXX)
trap "rm -f $tmp/scp $tmp/guide; rmdir $tmp" EXIT
cat > "$tmp/scp"
echo "$1  $tmp/scp" | sha256sum -c -
chmod 700 "$tmp/scp"
cp lil/guide "$tmp/guide"
echo "echo \"  scp file user@host:/path/   Copy via SSH. From a Mac use scp -O for this board.\"" >> "$tmp/guide"
chmod 755 "$tmp/guide"
sh -n "$tmp/guide"
mv "$tmp/scp" lil/scp
ln -s lil/scp scp
mv -f "$tmp/guide" lil/guide
sync
guide | grep "  scp file"
which scp
REMOTE
)
userland/apps/connect "exec /usr/tl59/sh -c '$script' install $hash" <.work/ssh/scp
