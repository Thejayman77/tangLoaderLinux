set -eu
umask 077
d=$1
cd /usr/tl59
for file in news lil/news lil/installed/news lil/apps/news lil/repo/news.gz lil/pre88; do
    test ! -e "$file" && test ! -L "$file" || exit 1
done
if command -v news >/dev/null || grep -q '^news ' lil/repo/index; then echo 'news exists'; exit 1; fi
cat lil/repo/index "$d/row" > "$d/index"
cp -p lil/guide "$d/guide"
echo "echo '  news               Usenet reader. /word finds groups, * saves a favorite.'" >> "$d/guide"
mkdir lil/pre88
cp -p lil/repo/index lil/guide lil/pre88/
sync
mv "$d/news.gz" lil/repo/news.gz
mv "$d/index" lil/repo/index
pkg install news
ln -sT ../../news lil/apps/news
mv "$d/guide" lil/guide
sync
pkg verify news
HOME="$d"
export HOME
printf 'q\n' | lil/apps/news > "$d/menu"
grep -q 'comp.sys.cbm' "$d/menu"
echo 'Launcher and starter groups OK'
printf '1\n*\n1\nh\nq\n' | lil/apps/news > "$d/live" 2>&1
if grep -q 'Page 1/.*Enter more' "$d/live" && grep -q '^comp.sys.cbm 1 [1-9]' "$d/.lil-news"; then
    echo 'Live group, overview, article and saved position OK'
else
    tail -c 950 "$d/live"
    echo 'Live check incomplete'
    exit 1
fi
