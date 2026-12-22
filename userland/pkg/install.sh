set -eu
cd /usr/tl59
for p in center lil/center pkg lil/pkg lil/repo lil/installed; do
    if [ -e "$p" ] || [ -L "$p" ]; then echo "$p exists"; exit 1; fi
done
test -x lua
test -f lil/guide
cp -p lil/guide "$1/guide.new"
cat "$1/guide.extra" >> "$1/guide.new"
sh -n "$1/guide.new"
mkdir lil/installed
mv "$1/repo" lil/repo
mv "$1/pkg" lil/pkg
mv "$1/center" lil/center
chmod 700 lil/pkg lil/center
ln -sT lil/center center
ln -sT lil/pkg pkg
mv -f "$1/guide.new" lil/guide
sync
guide | tail -2
pkg list
