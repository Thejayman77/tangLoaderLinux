set -eu
umask 077
cd /usr/tl59
for n in lil fm lua lab ssh ssh-start scp pkg dbclient dropbear dropbearkey dropbearmulti; do
    if [ -e "$n" ] || [ -L "$n" ]; then echo "$n exists"; exit 1; fi
done
stage=$(mktemp -d /usr/tl59/.apps.XXXXXX)
echo "Staging in $stage"
cd "$stage"
wget -T 90 -qO apps.tgz "$1"
echo "$2  apps.tgz" | sha256sum -c -
mkdir -p pair/.ssh examples repo installed
tar xzf apps.tgz
rm apps.tgz
chmod 700 fm lua scp pkg dropbearmulti lab ssh-start
for n in dropbearkey dropbear ssh dbclient; do ln -s dropbearmulti "$n"; done
for n in client host; do
    ./dropbearkey -t ed25519 -f "pair/$n" > "$n.info"
    grep '^ssh-ed25519 ' "$n.info" > "pair/$n.pub"
    rm "$n.info"
    echo "$n"
    cat "pair/$n.pub"
done
./lua -v
./ssh -V
cp -p ../guide guide.original
cat guide.original guide.extra > guide
chmod 755 guide
sync
echo READY
