set -eu
umask 077
d=$1
cd /usr/tl59
echo '98d6a529467423258f951223e4e482db48abc9d84c9b49b4c844379046a86ef1  lil/launch80' | sha256sum -c -
echo 'f4191d31e8be883f2e0c3997062226a76f803c968698d912fc8329ed2fd38c5d  lil/pkg' | sha256sum -c -
test ! -e lil/apps
test ! -e lil/pre82
test -x lab && test -x /bin/nano
sh -n "$d/pkg"
for app in edit pulse spark irc; do
    if command -v "$app" >/dev/null || test -e "lil/installed/$app" || test -e "lil/repo/$app.gz" || grep -q "^$app " lil/repo/index; then
        echo "Conflict $app"; exit 1
    fi
done
mkdir "$d/apps"
for app in web fm lab edit pulse spark irc; do ln -s "../../$app" "$d/apps/$app"; done
cat lil/repo/index "$d/rows" > "$d/index"
chmod 755 "$d/launch" "$d/pkg"
mkdir lil/pre82
for f in lil/launch80 lil/pkg lil/repo/index lil/guide; do cp -p "$f" lil/pre82/; done
cp -p lil/guide "$d/guide"
cat >> "$d/guide" <<'HELP'
echo '  edit [file]        Code Desk. Edit, syntax-check and run Lua. Or open a file in Nano.'
echo '  pulse              Live CPU, memory and network. q quits.'
echo '  spark              Light the grid. Enter B2 to start, u to undo, q to quit.'
echo '  irc                IRC with TLS on 6697. /quit to leave.'
echo '  pkg get NAME URL   Install a catalog command from a checked download.'
HELP
for app in edit pulse spark irc; do mv "$d/$app.gz" "lil/repo/$app.gz"; done
mv "$d/index" lil/repo/index
mv "$d/pkg" lil/pkg
for app in edit pulse irc; do pkg install "$app"; done
pkg get spark "$2/spark" || pkg install spark
mv "$d/apps" lil/apps
mv "$d/guide" lil/guide
mv "$d/launch" lil/launch80
sync
sha256sum lil/launch80 lil/pkg
lil/apps/pulse --once
printf 'b2\nd4\nq\n' | lil/apps/spark | grep 'All lit'
printf '\n' | lil/apps/irc
