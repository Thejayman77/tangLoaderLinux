#!/bin/sh
# One user-started session. Only the paired Mac key can log in.
set -eu
umask 077
: "${LIL_SSH:?Run the SSH client trial in this shell first}"
bin=$LIL_SSH
test -x "$bin/dropbear"
test -s "$bin/client"
export PATH=/usr/tl59:/sbin:/bin:/usr/bin
export HOME="$bin"
base=http://@HOST@:8050
phase=start
auth=
tmp=
pid=
cleanup() {
    trap - EXIT INT TERM HUP
    if [ -n "$pid" ]; then
        kill "$pid" 2>/dev/null || :
        wait "$pid" 2>/dev/null || :
    fi
    if [ -n "$auth" ]; then
        rm "$auth/authorized_keys" 2>/dev/null || :
        rmdir "$auth" || :
    fi
    if [ -n "$tmp" ]; then
        rm "$tmp/host" "$tmp/host.pub" "$tmp/keyinfo" "$tmp/pid" 2>/dev/null || :
        rm "$tmp/.ssh/known_hosts" 2>/dev/null || :
        rmdir "$tmp/.ssh" 2>/dev/null || :
        rmdir "$tmp" || :
    fi
    echo "SSH server stopped ($phase)"
    wget -T 4 -qO /dev/null "$base/status/$phase" || :
}
trap cleanup EXIT
trap 'exit 0' INT HUP TERM
tmp=$(mktemp -d /tmp/sshd.XXXXXX)
# CP41 copied the Mac UID onto /root. Use root-owned devtmpfs so the
# temporary key passes Dropbear ownership checks and stays off the SD.
auth=$(mktemp -d /dev/.lil-ssh.XXXXXX)
echo '@LOGIN@' > "$auth/authorized_keys"
phase=key
"$bin/dropbearkey" -t ed25519 -f "$tmp/host" > "$tmp/keyinfo"
hostkey=$(awk '$1=="ssh-ed25519"{print $2; exit}' "$tmp/keyinfo")
client=$(awk '$1=="ssh-ed25519"{print $2; exit}' "$bin/keyinfo")
test -n "$hostkey"
test -n "$client"
phase=pair
# Only public material is registered. Use URL-safe Base64 for path segments.
pair=$(printf '%s.%s' "$client" "$hostkey" | tr '/+' '_-')
wget -qT 8 -O /dev/null "$base/pair/@ID@/$pair"
mkdir -p "$tmp/.ssh"
echo '@HOST@ @PEER@' > "$tmp/.ssh/known_hosts"
phase=loopback
ifconfig lo 127.0.0.1 up
phase=listen
"$bin/dropbear" -F -s -I 900 -p 127.0.0.1:2222 -r "$tmp/host" -P "$tmp/pid" -D "$auth" &
pid=$!
sleep 1
kill -0 "$pid"
phase=link
echo "Connecting to the paired Mac. Ctrl+C here stops SSH."
HOME="$tmp" "$bin/ssh" -N -T -K 30 -o BatchMode=yes -o StrictHostKeyChecking=yes \
    -o ExitOnForwardFailure=yes -i "$bin/client" -p 2229 \
    -R 127.0.0.1:2227:127.0.0.1:2222 lil@@HOST@
phase=closed
