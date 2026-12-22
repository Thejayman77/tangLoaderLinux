# Add missing commands only. Reject changes to any existing catalog row.
set -eu
cd /usr/tl59/lil/repo
new="$1/repo"
while IFS= read -r row; do
    grep -Fxq "$row" "$new/index" || { echo "Installed catalog differs, stopped"; exit 1; }
done < index
for f in "$new"/*.gz; do
    dest=${f##*/}
    if [ -e "$dest" ] || [ -L "$dest" ]; then
        cmp "$f" "$dest" || exit 1
    else
        ln -T "$f" "$dest"
    fi
done
cp -p index "$1/previous"
mv -f "$1/previous" index.previous
mv -f "$new/index" index
sync
pkg list
