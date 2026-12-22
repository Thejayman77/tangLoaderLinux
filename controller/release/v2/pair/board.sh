#!/bin/sh
# Offline pairing. Generated on the Mac with public keys only.
set -eu
umask 077
export PATH=/usr/tl59:/bin:/usr/bin:/sbin
media=/mnt/usb/LILPAIR
base=/usr/tl59/lil
request='@REQUEST@'
die() { echo "STOP. $*" >&2; exit 1; }
absent() { [ ! -e "$1" ] && [ ! -L "$1" ]; }
cd "$base"
absent "$media/REPLY.TXT" || die 'Reply already exists on USB.'
if absent pair; then
    echo 'This Mac can log in as root while ssh-start is active.'
    printf 'Type PAIR to approve this Mac at @MAC@ > '
    read -r yes
    [ "$yes" = PAIR ] || die 'Cancelled.'
    stage=$(mktemp -d .pair.XXXXXX)
    trap 'rm -rf "$stage"' EXIT
    mkdir "$stage/.ssh"
    echo '@MAC@' > "$stage/mac"
    echo '@MAC@ @RELAY@' > "$stage/.ssh/known_hosts"
    echo '@LOGIN@' > "$stage/login.pub"
    echo "$request" > "$stage/request"
    for n in client host; do
        dropbearkey -t ed25519 -f "$stage/$n" > "$stage/info"
        awk '$1=="ssh-ed25519" && length($2)==68 {print $1, $2; found++}
             END {if (found!=1) exit 1}' "$stage/info" > "$stage/$n.pub"
    done
    rm "$stage/info"
    sync
    absent pair || die 'Pairing already exists.'
    mv "$stage" pair
    trap - EXIT
    sync
else
    [ -d pair ] && [ ! -L pair ] && [ -f pair/request ] &&
        [ "$(cat pair/request)" = "$request" ] || die 'Already paired. Existing keys unchanged.'
fi
# Only export canonical public fields. Retrying the same request reuses the keys.
reply="$media/REPLY.TXT"
set -C
(
    echo "$request"
    for n in client host; do
        awk '$1=="ssh-ed25519" && length($2)==68 {print $1, $2; found++}
             END {if (found!=1) exit 1}' "pair/$n.pub" || exit 1
    done
) > "$reply"
sync
echo 'Record the first 16 digits of this reply hash for the Mac.'
sha256sum "$reply"
echo 'Run usb eject before moving the stick.'
