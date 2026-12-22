set -eu
umask 077
d=$1
cd /usr/tl59
test "$(readlink share)" = lil/installed/share
test "$(readlink lil/apps/share)" = ../../share
test ! -e lil/pre90
test "$(grep -c '^share ' lil/repo/index)" = 1
grep -q '^share optional 1\.0 ae1f9ffb9b4e85699727f07719b18c6b4aff6688824353cb4fb855d8919ff9fb ' lil/repo/index
pkg verify share
while IFS= read -r line; do
    case "$line" in
        "share "*) cat "$d/row" ;;
        *) printf '%s\n' "$line" ;;
    esac
done < lil/repo/index > "$d/index"
mkdir lil/pre90
for f in lil/installed/share lil/repo/share.gz lil/repo/index; do cp -p "$f" lil/pre90/; done
if test -e lil/repo/index.previous; then cp -p lil/repo/index.previous lil/pre90/; fi
cp -p lil/repo/index "$d/previous"
sync
mv "$d/previous" lil/repo/index.previous
mv "$d/share.gz" lil/repo/share.gz
mv "$d/index" lil/repo/index
if ! pkg update share; then
    cp -p lil/pre90/share.gz lil/repo/share.gz
    cp -p lil/pre90/index lil/repo/index
    if test -e lil/pre90/index.previous; then cp -p lil/pre90/index.previous lil/repo/index.previous; else rm -f lil/repo/index.previous; fi
    sync
    exit 1
fi
sync
pkg verify share
