set -eu
umask 077
d=$1
cd /usr/tl59
test "$(readlink irc)" = lil/installed/irc
test "$(readlink lil/apps/irc)" = ../../irc
test ! -e lil/pre83
test "$(grep -c '^irc ' lil/repo/index)" = 1
grep -q '^irc optional 1\.0 404eb5fb19e6de92a4123b2380f492fd6c08886ea67213ccb416743e2cba7c6b ' lil/repo/index
pkg verify irc
while IFS= read -r line; do
    case "$line" in
        "irc "*) cat "$d/row" ;;
        *) printf '%s\n' "$line" ;;
    esac
done < lil/repo/index > "$d/index"
gunzip -c "$d/irc.gz" > "$d/irc"
read -r name kind version hash rest < "$d/row"
echo "$hash  $d/irc" | sha256sum -c -
chmod 700 "$d/irc"
# Test persistence in the disposable staging directory. No IRC connection.
HOME="$d"
export HOME
printf '+ irc.example.org #retro\nq\n' | "$d/irc" > /dev/null
printf '4\n\n' | "$d/irc" > "$d/menu"
grep -q 'Nickname on irc.example.org' "$d/menu"
grep -q '#retro' "$d/menu"
printf '%s\n' '- 4' q | "$d/irc" > /dev/null
test ! -s "$d/.lil-irc"
echo 'Favorite save, reload, selection and removal OK'
mkdir lil/pre83
for f in lil/installed/irc lil/repo/irc.gz lil/repo/index; do cp -p "$f" lil/pre83/; done
sync
mv "$d/irc.gz" lil/repo/irc.gz
mv "$d/irc" lil/installed/irc
mv "$d/index" lil/repo/index
sync
printf 'q\n' | lil/apps/irc
pkg verify irc
