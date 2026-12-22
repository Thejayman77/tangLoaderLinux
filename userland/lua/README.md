# Lua for tangUX

The trial uses the [Lua 5.5.1 source archive](https://www.lua.org/ftp/)
and the local RV32IMA musl toolchain built by userland/build.sh. Run from
the repository root with that toolchain already present.

    bash userland/lua/build.sh
    python3 userland/lua/serve.py

The build checks the upstream SHA-256 and produces .work/lua/lua. It uses
the POSIX interfaces and standard Lua numeric types, without a dynamic
loader or readline. Pure Lua modules work. Shared C libraries are disabled.
The package carries the Lua and musl notices. The server accepts requests
from Unit 1 and prints the command for the device. Use on the trusted LAN.

## On the Tang

Source the downloaded /tmp/l using a dot and a space. The script checks
the archive hash, extracts under /tmp, runs check.lua and opens the Lua
prompt. It reports the check outcome to the development Mac. It sends
no Lua commands, user files or program output.

At the Lua prompt, try the following lines individually.

    hello()
    mandel()
    guess()
    help()

Use Ctrl+D to return to the shell. For the rest of this shell session,
`lua` starts a plain interpreter, and `. /tmp/l` returns to the examples
without downloading again. Run `lua /mnt/usb/example.lua` to read a
trusted script from a mounted stick. The script runs as the shell user.

To keep your first program under /root, choose a new filename.

    cd
    nano squares.lua

Enter the following, save with Ctrl+O then Enter, and exit with Ctrl+X.

    for n = 1, 10 do
        print(n, n*n)
    end

Run it with `lua squares.lua`. Files in /root persist. The interpreter
and examples live in RAM and disappear on reboot. No login script,
controller, kernel, SD layout or FPGA changes are required.
