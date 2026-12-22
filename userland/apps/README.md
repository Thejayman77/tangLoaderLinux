# Unit 1 applications

The installed tree is /usr/tl59/lil on ext4. The normal console and
Dropbear both search /usr/tl59. No boot changes or download is required.

| Command | Use |
| --- | --- |
| `fm` | Two panes, Tab switches, q leaves. Needs 128 columns and 32 rows. |
| `lua` | Plain Lua 5.5.1 prompt. Pass a script path to run it. |
| `lab` | Lua with hello(), mandel() and guess(). Ctrl+D quits. |
| `ssh user@host` | Outbound Dropbear client. Ed25519 host keys. |
| `ssh-start` | Foreground access from the paired Mac. Ctrl+C stops access. |
| `pkg list` | [Offline package manager](../pkg/README.md) for optional commands. |
| `web` | [Text browser](../web/README.md). Install with `pkg install web` if absent. |
| `guide` | Local help with these commands and the original system tools. |

## Copy files

With ssh-start connected, run these from the project root on the Mac.
Use a new filename at the destination. SCP can overwrite existing files.

    userland/apps/scp ./hello.lua lil:/root/hello.lua
    userland/apps/scp lil:/root/hello.lua ./returned.lua

The wrapper uses OpenSSH with -O and the same pinned config as connect.
Dropbear provides classic SCP over SSH. SFTP is unavailable. Stick to
simple filenames because the remote shell interprets paths. Start one
transfer at a time on this low-memory board. Both directions work without
enabling Remote Login on the Mac. The Tang can also run scp as a client
for separate SSH servers with compatible keys and a remote scp command.
Only Mac-initiated transfers have been tested on Unit 1.

## Reconnect

Run `userland/apps/relay` on the paired Mac from the repository root.
Leave one copy running. Type `ssh-start` on the Tang, then run
`userland/apps/connect` in another Mac terminal for a shell or
`userland/apps/connect 'uname -sm'` for a single command.

The board initiates SSH to the paired computer on port 2230.
The relay accepts the pinned board key and only forwards Mac loopback
port 2226 to Tang loopback port 2223. The second SSH connection grants
root on the Tang using the paired Mac login key. No passwords or Mac
Remote Login. The Mac and board IPs are specific to this development LAN.
The board's private keys stay under /usr/tl59/lil/pair. The Mac's private
keys live in ~/.local/share/lil-linux/unit1. Protect both directories.
Never include either pairing directory in a release image. The live
authorized_keys copy uses root-owned devtmpfs because the installed
/root directory belongs to UID 501. Starting the relay alone on the Mac
does not activate SSH on the Tang.

## Reproduce the initial install

Use the FM, Lua and SSH builds and the Python environment described in
[the SSH trial](../ssh/README.md). Start with a working paired trial
connection. Run `bash userland/ssh/build-scp.sh` after the SSH build. Build the native packages with `bash userland/pkg/build.sh` and `bash userland/web/build.sh` before packaging.
For an existing Phase 1 install without SCP, run `bash userland/apps/add-scp.sh`
from the Mac over the installed relay instead of reinstalling.

The following is a first install on Unit 1 only. It refuses existing
commands. Keep the live pairing for future sessions.

1. Run `.work/ssh/host/bin/python userland/apps/package.py` on the Mac.
   It prints a URL and digest and serves the package once to Unit 1.
   The archive includes public pins and licenses. No private keys.
2. Set CFG to the authenticated trial's SSH config. Run the following
   with the printed URL and SHA-256. Read the staging path from the log.

       ssh -F "$CFG" lil "exec /usr/tl59/sh -s -- $URL $SHA" < userland/apps/stage.sh > stage.log
       .work/ssh/host/bin/python userland/apps/pin.py < stage.log
       ssh -F "$CFG" lil "exec /usr/tl59/sh -s -- $BASENAME" < userland/apps/install.sh

   BASENAME is only the .apps.XXXXXX part. The script retains the previous
   guide, links commands into PATH, syncs the SD and runs a small check.
3. Start the Mac relay. Stop the foreground trial and run ssh-start.

To undo the install, stop ssh-start and use the original trial connection
with `ssh -F "$CFG" lil 'exec /usr/tl59/sh -s' < userland/apps/rollback.sh`.
It checks the links, restores the original guide and moves the installed
directory, including the paired keys, to the printed private backup path.
Rollback has not been exercised on Unit 1.
