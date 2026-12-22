#!/bin/sh
# Generated for a single guest baseline. Run from the local console.
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
umask 077
self=$(cd "$(dirname "$0")" && pwd)/$(basename "$0")
cd /
j=usr/.lil-v2
apps=usr/tl59
payload=${self%/*}/V2.TGZ
die() { echo "STOP. $*" >&2; exit 1; }
absent() { [ ! -e "$1" ] && [ ! -L "$1" ]; }
dir() { [ -d "$1" ] && [ ! -L "$1" ] || die "Expected directory $1"; }
file() { [ -f "$1" ] && [ ! -L "$1" ] || die "Expected file $1"; }
digest() {
    file "$1"
    sum=$(sha256sum "$1") || die "Cannot read $1"
    sum=${sum%% *}
}
verify() { digest "$1"; [ "$sum" = "$2" ] || die "Changed $1"; }
changes() {
    while read -r name before after; do
        "$1" "$name" "$before" "$after"
    done <<'CHANGED'
@CHANGES@
CHANGED
}
while read -r d; do dir "$d"; done <<'DIRS'
@DIRECTORIES@
DIRS
baseline() {
    absent "$j" || die "Journal exists. Use status or rollback."
    absent "$apps" || die "Existing apps or pairing. Keep this installation."
    while read -r name target; do
        [ -L "$name" ] && [ "$(readlink "$name")" = "$target" ] || die "Changed link $name"
    done <<'LINKS'
@DEPENDENCIES@
LINKS
    while read -r name; do
        [ -x "$name" ] || die "Missing execute permission on $name"
    done <<'EXEC'
@EXECUTABLES@
EXEC
    while read -r hash name; do verify "$name" "$hash"; done <<'BASE'
@BASE@
BASE
    file "$payload"
    free=$(df -Pk . | awk 'NR==2 {print $4}')
    [ "$free" -ge 12288 ] || die "Need 12 MiB free on the Linux partition."
    echo 'Clean baseline verified.'
}
backup() {
    mkdir -p "$stage/old/${1%/*}"
    cp -p "$1" "$stage/old/$1"
    verify "$stage/old/$1" "$2"
}
install_file() {
    verify "$1" "$2"
    verify "$j/new/$1" "$3"
    mv "$j/new/$1" "$1"
}
install_other() {
    if [ "$1" != bin/session ]; then install_file "$@"; fi
}
install_session() {
    if [ "$1" = bin/session ]; then install_file "$@"; fi
}
inspect() {
    verify "$j/old/$1" "$2"
    digest "$1"
    case "$sum" in
        "$2") old=$((old+1));;
        "$3") new=$((new+1));;
        *) die "Local edit to $1. Preserve it before recovery.";;
    esac
}
journal() {
    dir "$j"
    dir "$j/new"
    dir "$j/new/usr"
    dir "$j/old"
    for d in bin usr usr/bin usr/share usr/share/terminfo usr/share/terminfo/74 usr/share/terminfo/t; do
        dir "$j/old/$d"
    done
    file "$j/update.sh"
    cmp "$self" "$j/update.sh" || die "Different updater in journal"
    old=0 new=0 location=
    changes inspect
    for d in "$apps" "$j/new/$apps" "$j/retired"; do
        if ! absent "$d"; then
            dir "$d"
            file "$d/.upgrade99"
            [ "$(cat "$d/.upgrade99")" = '@SHA@' ] || die "Unknown app directory"
            [ -z "$location" ] || die "Ambiguous app directories"
            location=$d
        fi
    done
    if [ -z "$location" ] && [ "${1:-}" != recovery ]; then die "Missing app directory"; fi
}
restore() {
    digest "$1"
    if [ "$sum" = "$3" ]; then
        tmp=$(mktemp "$j/restore.XXXXXX")
        cp -p "$j/old/$1" "$tmp"
        verify "$tmp" "$2"
        mv "$tmp" "$1"
    fi
}
case "${1:-check}" in
check)
    baseline
    verify "$payload" '@SHA@'
    echo 'Payload verified.'
    ;;
apply)
    baseline
    stage=$(mktemp -d usr/.lil-stage.XXXXXX)
    trap 'rm -rf "$stage"' EXIT
    mkdir "$stage/new"
    cp "$self" "$stage/update.sh"
    cmp "$self" "$stage/update.sh"
    changes backup
    cp "$payload" "$stage/V2.TGZ"
    verify "$stage/V2.TGZ" '@SHA@'
    (
        cd "$stage/new"
        umask 022
@APPDIRS@
        tar xzf ../V2.TGZ
        sha256sum -c - >/dev/null <<'CHECKS'
@CHECKS@
CHECKS
@LINKS@
        echo '@SHA@' > "$apps/.upgrade99"
    )
    rm "$stage/V2.TGZ"
    absent "$j" || die "Journal already exists"
    mv "$stage" "$j"
    trap - EXIT
    sync
    echo 'Recovery command is sh /usr/.lil-v2/update.sh rollback'
    absent "$apps" || die "Existing apps"
    mv "$j/new/$apps" "$apps"
    changes install_other
    sync
    changes install_session
    sync
    echo 'Guest updated. Eject USB and save and exit.'
    ;;
status)
    if absent "$j"; then echo 'No upgrade journal.'; exit 0; fi
    journal
    case "$location:$new" in
        "$apps:5") echo 'Upgrade installed.';;
        "$j/retired:0") echo 'Original files restored. Apps retained in journal.';;
        *) echo 'Interrupted upgrade. Run rollback.'; exit 2;;
    esac
    ;;
rollback)
    journal recovery
    # Restore session first so a fresh shell never depends on retired apps.
    changes restore
    sync
    if [ -z "$location" ]; then
        echo 'Original files restored. Missing apps. Preserve the journal for investigation.'
        exit 0
    fi
    if [ "$location" != "$j/retired" ]; then mv "$location" "$j/retired"; fi
    sync
    echo 'Original files restored. Apps and keys retained in /usr/.lil-v2/retired. Reboot with the original boot set.'
    ;;
discard)
    journal
    [ "$location" = "$j/retired" ] && [ "$old" = 5 ] && absent "$apps" ||
        die "Discard requires a completed rollback."
    echo 'Permanently remove retired apps, private keys, edits and rollback files.'
    printf 'Type DISCARD to confirm > '
    read -r answer
    [ "$answer" = DISCARD ] || die "Cancelled."
    journal
    [ "$location" = "$j/retired" ] && [ "$old" = 5 ] && absent "$apps" ||
        die "State changed."
    awk '$2 ~ "^/usr/[.]lil-v2(/|$)" {exit 1}' /proc/mounts || die "Check journal mounts."
    rm -rf "$j"
    sync
    absent "$j" || die "Journal removal incomplete."
    echo 'Journal discarded. Run check before another upgrade.'
    ;;
*) die 'Usage: sh UPDATE.SH check|apply|status|rollback|discard';;
esac
