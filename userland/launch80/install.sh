set -eu
umask 077
cd /usr/tl59
d=$1
test ! -e lil/launch80
test ! -e lil/session79
echo 'ba165a7aa99e432d622650d16744fe2adc958d15a96a6c6983d8bfcf17da3521  /bin/session' | sha256sum -c -
pkg verify web
pkg verify fm
sh -n "$d/session"
chmod 755 "$d/session" "$d/launch80"
"$d/launch80"
echo 'No selection, returned to shell'
cp -p /bin/session lil/session79
mv "$d/launch80" lil/launch80
mv "$d/session" /bin/session
sync
sha256sum /bin/session lil/launch80
