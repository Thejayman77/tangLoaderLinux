# Source this in ash to keep the lua command in PATH after Ctrl+D.
lil_lua_trial() {
    local base=http://@HOST@:8048 digest=@SHA@ dir result
    if [ -n "${LIL_LUA:-}" ] && [ -x "$LIL_LUA/lua" ] && [ -f "$LIL_LUA/$digest" ]; then
        "$LIL_LUA/lua" -i "$LIL_LUA/start.lua"
        return
    fi
    dir=$(mktemp -d /tmp/lua.XXXXXX) || return 1
    (
        set -e
        cd "$dir"
        echo "Downloading Lua 5.5.1 into RAM..."
        wget -O package.tgz "$base/lua.tgz"
        echo "$digest  package.tgz" | sha256sum -c -
        tar xzf package.tgz
        rm package.tgz
        chmod 700 lua
        LIL_LUA="$dir" ./lua check.lua
        touch "$digest"
    )
    result=$?
    if [ "$result" -ne 0 ]; then
        echo "Lua trial stopped. Exit code $result."
        wget -qT 4 -O /dev/null "$base/failed?$result" || :
        return "$result"
    fi
    export LIL_LUA="$dir" PATH="$dir:$PATH"
    wget -qT 4 -O /dev/null "$base/pass" || :
    "$dir/lua" -i "$dir/start.lua"
}
lil_lua_trial
unset -f lil_lua_trial
