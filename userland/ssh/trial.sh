# Source in ash. Private keys stay in the temporary directory on the Tang.
lil_ssh_trial() {
    local dir base=http://@HOST@:8049 result
    dir=$(mktemp -d /tmp/ssh.XXXXXX) || return 1
    (
        set -e
        umask 077
        cd "$dir"
        export HOME="$dir"
        phase=download
        trap 'wget -T 5 -qO /dev/null "$base/status/$phase" || :' EXIT
        echo "Downloading Dropbear into RAM..."
        wget -O ssh.tgz "$base/ssh.tgz"
        echo "@SHA@  ssh.tgz" | sha256sum -c -
        tar xzf ssh.tgz
        rm ssh.tgz
        chmod 700 dropbearmulti
        for tool in ssh dbclient dropbearkey dropbear; do ln -s dropbearmulti "$tool"; done
        phase=key
        mkdir .ssh
        echo '@HOST@ @PUB@' > .ssh/known_hosts
        ./dropbearkey -t ed25519 -f client > keyinfo
        public=$(awk '$1=="ssh-ed25519"{print $2; exit}' keyinfo)
        test -n "$public"
        phase=register
        wget -T 8 -qO /dev/null "$base/key/@ID@/$public"
        phase=connect
        echo 'Checking SSH connection to the Mac...'
        ./ssh -T -o StrictHostKeyChecking=yes -p 2228 -i "$dir/client" lil@@HOST@ check-@ID@ > result
        cat result
        grep -qx 'LIL SSH OK @ID@' result
        phase=pass
    )
    result=$?
    if [ "$result" -ne 0 ]; then
        echo "SSH trial stopped. Exit code $result."
        return "$result"
    fi
    export LIL_SSH="$dir" PATH="$dir:$PATH"
    echo "SSH client ready. Try ssh -V"
}
lil_ssh_trial
unset -f lil_ssh_trial
