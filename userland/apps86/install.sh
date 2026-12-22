set -eu
umask 077
d=$1
cd /usr/tl59
test ! -e lil/pre86
echo 'a27a2c7e86c1bab918068846c497ac7850d635e305e844a87fb83d3e4abe42d9  lil/pkg' | sha256sum -c -
for app in center bbs; do
    for file in "$app" "lil/$app" "lil/installed/$app" "lil/apps/$app" "lil/repo/$app.gz"; do
        test ! -e "$file" && test ! -L "$file" || exit 1
    done
    if command -v "$app" >/dev/null || grep -q "^$app " lil/repo/index; then exit 1; fi
done
sh -n "$d/pkg"
chmod 700 "$d/pkg" "$d/center"
read -r name kind version digest rest < "$d/rows"
test "$name" = center
echo "$digest  $d/center" | sha256sum -c -
gunzip -c "$d/bbs.gz" > "$d/bbs-check"
chmod 700 "$d/bbs-check"
printf 'q\n' | "$d/bbs-check"  > /dev/null
cat lil/repo/index "$d/rows" > "$d/index"
cp -p lil/guide "$d/guide"
cat >> "$d/guide" <<'HELP'
echo '  center             Application Center. Install, run, verify, update and remove.'
echo '  bbs                Telnet bulletin boards. Ctrl+] hangs up. Unencrypted.'
HELP
mkdir lil/pre86
for f in lil/pkg lil/guide lil/repo/index; do cp -p "$f" lil/pre86/; done
sync
mv "$d/bbs.gz" lil/repo/bbs.gz
mv "$d/center" lil/center
ln -sT lil/center center
mv "$d/pkg" lil/pkg
mv "$d/index" lil/repo/index
pkg install bbs
for app in center bbs; do ln -s "../../$app" "lil/apps/$app"; done
mv "$d/guide" lil/guide
sync
pkg verify center
printf 'q\n' | lil/apps/bbs | grep 'BBS TERMINAL'
printf 'vjq' | lil/apps/center > "$d/screen"
grep -q 'APPLICATION CENTER' "$d/screen"
grep -q 'SHA-256 OK' "$d/screen"
grep -q 'bulletin boards' "$d/screen"
echo 'Application Center list, verify and quit passed'
