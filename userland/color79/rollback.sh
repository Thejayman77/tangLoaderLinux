# Unit 1. Restore the pre-color session and applications while retaining backups.
set -eu
cd /usr/tl59
old=/usr/tl59/lil/precolor79
test -d "$old"
test -f "$old/session"
test -f "$old/index"
test -f "$old/guide"
test -f "$old/web.gz"
pkg verify fm
pkg verify web
# Do not roll back a newer catalog with unrelated additions.
tmp=$(mktemp -d /usr/tl59/.restore.XXXXXX)
trap 'rm -rf "$tmp"' EXIT
grep -v -e '^web ' -e '^fm ' "$old/index" > "$tmp/orig"
grep -v -e '^web ' -e '^fm ' lil/repo/index > "$tmp/live"
cmp "$tmp/orig" "$tmp/live"
restore() {
    cp -p "$old/$1" "$tmp/next"
    mv -f "$tmp/next" "$2"
}
restore session /bin/session
restore guide lil/guide
restore fm lil/fm
restore web lil/installed/web
restore web.gz lil/repo/web.gz
restore index lil/repo/index
for prefix in t 74; do
    if test -f "$old/ti.$prefix"; then restore "ti.$prefix" "/usr/share/terminfo/$prefix/tl128"; fi
done
rm -f colors lil/color-profile
sync
pkg verify fm
pkg verify web
