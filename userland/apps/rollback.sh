set -eu
cd /usr/tl59
test -f lil/guide.original
names='fm lua lab ssh ssh-start dbclient dropbear dropbearkey dropbearmulti'
if [ -f lil/scp ]; then names="$names scp"; fi
if [ -f lil/pkg ]; then
    names="$names pkg"
    for item in lil/installed/*; do
        [ -e "$item" ] || continue
        echo "Remove optional commands with pkg first, including ${item##*/}."
        exit 1
    done
fi
for n in $names guide; do
    test "$(readlink "$n")" = "lil/$n"
done
backup=$(mktemp -d /usr/tl59/.previous.XXXXXX)
cp -p lil/guide.original "$backup/guide"
mv -f "$backup/guide" guide
for n in $names; do rm "$n"; done
mv lil "$backup/lil"
sync
echo "Original guide restored. Apps and keys retained in $backup/lil."
