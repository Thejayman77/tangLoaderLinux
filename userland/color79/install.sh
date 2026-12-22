#!/usr/tl59/sh
set -eu
umask 077
cd /usr/tl59
d=$1
backup=/usr/tl59/lil/precolor79
test ! -e "$backup"
test ! -e colors
test ! -L colors
test ! -e lil/color-profile
test "$(readlink fm)" = lil/fm
test "$(readlink web)" = lil/installed/web
test "$(readlink guide)" = lil/guide
echo "c7123c5907225b3484806d86e73a152bc0328c46f464b14e255937c8076dcefd  /bin/session" | sha256sum -c -
echo "145248b41231b7388b038b54e61a96400b6dfd5314a37becb2c61642d2699ff6  lil/fm" | sha256sum -c -
echo "c9e622e41541775f0588df05db5235fa87088b98918fd7fd89e5c057bb9d10b7  lil/installed/web" | sha256sum -c -
grep -v -e '^web ' -e '^fm ' lil/repo/index > "$d/same"
grep -v -e '^web ' -e '^fm ' "$d/index" > "$d/new"
cmp "$d/same" "$d/new"
cp -p lil/guide "$d/guide"
echo "if [ -x /usr/tl59/colors ]; then echo '  colors             Show the ANSI palette. Try ls, ll, fm and web.'; fi" >> "$d/guide"
for f in colors color-profile session guide; do sh -n "$d/$f"; done
chmod 755 "$d"/colors "$d"/session "$d"/guide
chmod 700 "$d/fm" "$d/web"
chmod 644 "$d/tl128"
mkdir "$backup"
for f in /bin/session lil/guide lil/fm lil/installed/web lil/repo/index lil/repo/web.gz; do
    cp -p "$f" "$backup/"
done
for prefix in t 74; do
    dest=/usr/share/terminfo/$prefix/tl128
    if test -f "$dest"; then cp -p "$dest" "$backup/ti.$prefix"; fi
done
sync
mv "$d/fm" lil/fm
mv "$d/web" lil/installed/web
mv "$d/web.gz" lil/repo/web.gz
mv "$d/index" lil/repo/index
mv "$d/colors" colors
mv "$d/color-profile" lil/color-profile
mv "$d/guide" lil/guide
for prefix in t 74; do
    if test -f "$backup/ti.$prefix"; then
        cp -p "$d/tl128" "$d/ti.$prefix"
        mv "$d/ti.$prefix" "/usr/share/terminfo/$prefix/tl128"
    fi
done
mv "$d/session" /bin/session
sync
pkg verify fm
pkg verify web
guide | tail -1
ls --color=always -d /root /usr/tl59/fm /usr/tl59/lil/fm
echo 'Color theme installed'
