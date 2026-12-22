set -eu
cd /usr/tl59
case "$1" in .apps.??????) ;; *) exit 1 ;; esac
names='fm lua lab ssh ssh-start scp pkg center dbclient dropbear dropbearkey dropbearmulti'
for n in lil $names; do
    if [ -e "$n" ] || [ -L "$n" ]; then echo "$n exists"; exit 1; fi
done
for n in $names guide; do test -x "$1/$n"; done
for n in host client login.pub .ssh/known_hosts; do test -s "$1/pair/$n"; done
cmp guide "$1/guide.original"
mv "$1" lil
for n in $names; do ln -s "lil/$n" "$n"; done
ln -s lil/guide lil/guide.link
mv -f lil/guide.link guide
sync
echo INSTALLED
guide
lua -e 'assert(2^10 == 1024); print(_VERSION)'
lab <<'END'
hello()
END
ssh -V
