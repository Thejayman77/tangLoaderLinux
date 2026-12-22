set -eu
umask 077
cd /usr/tl59/lil
d=$1
echo '5628839cad743c6c0f6846bd1bfab4aa5c2237e2d01f7218e91fb102821329f2  /bin/session' | sha256sum -c -
echo '6d52b61f45fc1710fddbc5f7a236d28af1aa8dd00b0d16469560a939de415066  launch80' | sha256sum -c -
test ! -e launch80.orig
chmod 755 "$d/launch81"
cp -p launch80 launch80.orig
mv "$d/launch81" launch80
sync
sha256sum launch80
