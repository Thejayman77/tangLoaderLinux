set -eu
umask 077
d=$1
cd /usr/tl59
apps='desk share vault haul'
test ! -e lil/pre89
for app in $apps; do
    for f in "$app" "lil/installed/$app" "lil/apps/$app" "lil/repo/$app.gz"; do
        if test -e "$f" || test -L "$f"; then echo "Conflict $f"; exit 1; fi
    done
    if command -v "$app" >/dev/null || grep -q "^$app " lil/repo/index; then echo "Conflict $app"; exit 1; fi
done
cat lil/repo/index "$d/rows" > "$d/index"
cp -p lil/guide "$d/guide"
cat >> "$d/guide" <<'HELP'
echo "  desk               lil'Desk. Arrows and Enter or letters. q quits."
echo '  share              Paired network files. Exchange via ~/lil-share.'
echo '  vault              Lantern Vault. Type WASD moves and Enter.'
echo '  haul               Starhaul. Trade cargo across four ports.'
HELP
sh -n "$d/guide"
mkdir lil/pre89
cp -p lil/guide lil/repo/index lil/pre89/
sync
for app in $apps; do mv "$d/$app.gz" "lil/repo/$app.gz"; done
mv "$d/index" lil/repo/index
for app in $apps; do pkg install "$app"; ln -sT "../../$app" "lil/apps/$app"; done
mv "$d/guide" lil/guide
sync
printf '2345q' | lil/apps/desk > "$d/menu"
for t in 'Web Browser' 'Lua Lab' 'Lantern Vault' 'System Monitor'; do grep -q "$t" "$d/menu"; done
echo 'Desk menus OK'
printf 'd\nr\nq\n' | lil/apps/vault > "$d/map"
grep -q 'UNDERCROFT' "$d/map"
printf 'b 4 2\nj 2\ns\nq\n' | lil/apps/haul > "$d/game"
grep -q 'Docked at Brine' "$d/game"
grep -q 'All cargo sold' "$d/game"
echo 'Vault and Starhaul OK'
