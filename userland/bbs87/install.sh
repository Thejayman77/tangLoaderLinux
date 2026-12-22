set -eu
umask 077
d=$1
cd /usr/tl59
test "$(readlink bbs)" = lil/installed/bbs
test "$(readlink lil/apps/bbs)" = ../../bbs
test ! -e lil/pre87
test "$(grep -c '^bbs ' lil/repo/index)" = 1
grep -q '^bbs optional 1\.0 30b023ea78983b277cbf62c0d09a9db53a293bad843d67268da97e16f1983bf2 ' lil/repo/index
pkg verify bbs
while IFS= read -r line; do
    case "$line" in
        "bbs "*) cat "$d/row" ;;
        *) printf '%s\n' "$line" ;;
    esac
done < lil/repo/index > "$d/index"
mkdir lil/pre87
for f in lil/installed/bbs lil/repo/bbs.gz lil/repo/index; do cp -p "$f" lil/pre87/; done
if test -e lil/repo/index.previous; then cp -p lil/repo/index.previous lil/pre87/; fi
cp -p lil/repo/index "$d/previous"
sync
mv "$d/previous" lil/repo/index.previous
mv "$d/bbs.gz" lil/repo/bbs.gz
mv "$d/index" lil/repo/index
if ! pkg update bbs; then
    cp -p lil/pre87/bbs.gz lil/repo/bbs.gz
    cp -p lil/pre87/index lil/repo/index
    if test -e lil/pre87/index.previous; then cp -p lil/pre87/index.previous lil/repo/index.previous; else rm -f lil/repo/index.previous; fi
    sync
    exit 1
fi
sync
pkg verify bbs
# Exercise the installed launcher in a disposable home. Never dial a public board.
HOME="$d"
export HOME
printf '+ 3\n+ example.org:2323 My Board\nq\n' | lil/apps/bbs > /dev/null
printf 'f\nq\n' | lil/apps/bbs > "$d/menu"
grep -q '2 found' "$d/menu"
grep -q 'My Board' "$d/menu"
grep -q 'ISCA BBS' "$d/menu"
printf '%s\n' '- 3' '- 16' '/Amiga' q | lil/apps/bbs > "$d/menu"
test ! -s "$d/.lil-bbs"
grep -q '1 found' "$d/menu"
echo 'BBS phonebook, favorites, reload, removal and search OK'
