# V2 Linux payloads: reproduction from committed sources (A2)

Historical comparison from December 17, 2026. The tangUX installer,
app text, terminal description and covers changed on December 22. "Match" means byte-identical to the file in the
CP101 kit (or to the .work build output the kit was packaged from).

| Payload | Committed source path | Rebuild | Result |
|---|---|---|---|
| core/Linux.tlc | gateware/linux-v2 at 6a23f8b (includes Linux-specific USB edits on the bases in SOURCES.tsv) | `bash gateware/linux-v2/build.sh` (Gowin V1.9.12.04) | C6B0, CRC 86ce652d. Use the committed tree directly. The old gateware.py reconstructs the earlier CP79 tree only. Stage Linux.tlc in .work/v2-direct/ for packaging. |
| TLU77.TLX kernel | kernel/release-v2/normal (patch on Linux 6.12, config, times; produced by kernel.py) | `python3 -B controller/release/v2/kernel_rebuild.py kernel/release-v2/normal` (Alpine VM) | match (KERNEL_COMPARE_PASS) |
| TLU77.TLX init | kernel/net/start.c (+ sha.h from musl 1.2.5, userland/net47.sh) | rv32-gcc -s -Wall -Werror -DTL_NET47 | match |
| TLU77.TLX assembly | kernel/net/pack77.py logic, tools/bundle.py | | match (kernel + init + TLU77.dtb + OpenSBI) |
| CHECK.TLX | unchanged since rc67 | CP66 replay (portable/rebuild.py, checker.sh) | match proven in CP66; bytes identical to rc67 CHECK.TLX |
| fast50, irc, news | userland/tls50.sh and client build scripts | See below | V2 maps local build paths to relative paths. |
| INSTALL.TLX | controller/release/v2/installer.sh (CP99 recovery session, fixed UUID/hash seed/time, root ownership) | `bash controller/release/v2/installer.sh` | Standalone SD writer in kernel/root/install.c, SHA-256 67bb5f46d30be00866cef809d9c9b040d93a452de2607ff725d1d39e0ec6f477. The original V2 initramfs exceeds the 8 MiB RAM budget. |
| BusyBox, nano, wifi, CA store | userland recipes, pinned archives, CA bundle 82ffe333 | CP66 userland.sh | proven in CP66; distro92 copies are identical to the CP66-verified files |
| web, fm, vidtest, pulse, launch, center, bbs, desk, share | userland/*/build.sh | rebuilt into scratch | all match |
| Lua 5.5.1, Dropbear 2026.95, scp | userland/lua, userland/ssh (pinned archives) | rebuilt into scratch | all match |
| tl128 terminfo | userland/tl128.ti | tic (ncurses 6.0, macOS) | match |
| 15 Linux covers, DSHELL | controller/release/v2/art/linux_covers.py --desk, controller/release/v2/art/dos_covers.py | Pillow, macOS fonts | all match |
| TL91.COM | tangLoader tools/dos_guest/launch.asm (generate.py writes main/dos_guest.h) | the kit takes the firmware's embedded copy | changed (Larry branch removed) |

Fabric inputs of Linux.tlc are tangLoader 9857d20 plus tools/fabric.py (and
tools/card_shell.py for the shell); gateware.py verifies both derivations.
OpenSBI is Sipeed's reference binary (tools/setup.sh, reference.sha256).
The release source archive must carry the pinned CA bundle and upstream
archives (see release/audit in tangLoader).

## V2 candidate v2-rc1 (A3)

    bash controller/release/v2/build.sh v2 .work/v2-rc1
    python3 -B controller/release/v2/package.py .work/v2-rc1 .work/kit-v2rc1
    python3 -B controller/release/v2/verify.py .work/kit-v2rc1

Controller from tangLoader f2b013b as committed (no patches). Kit hashes:
controller-source.zip 1b651be2..., v2-rc1-internal.zip d08a682b...;
verify.py passed (59 PASS lines). Internal only; not the frozen release
candidate (A10).

### December 21 installer update

The original installer exhausted the Nano's 8 MiB during initramfs unpack.
The V2 installer now enters a single-purpose supervisor program through
OpenSBI. It uses the same partition-relative card port and reboot handshake.
The sparse stream stays in SDRAM once. The linker reserves 64 KiB for the
stack below the device tree. Normal Linux boot and CHECK.TLX are unchanged.

The installer build requires the RV32 toolchain's objcopy and a host C
compiler. It tests a fresh sparse disk, interrupted retry, corruption,
truncation and existing filesystem refusal, then compares every allocated
block to root.ext4. The controller and INSTALL.TLX must be updated together.
The older installer is recognized only in recovery records.

## V2 tangUX installer, December 22

With the cross compiler and guest inputs prepared, rebuild all three TLS
clients before assembling the filesystem. Use the pinned CA store above.
Run from the project root with a fresh .work/v2root destination.

    bash userland/tls50.sh
    CLIENT_OUT=.work/distro59/fast50 bash userland/client50.sh
    bash userland/apps82/build.sh
    bash userland/news88/build.sh
    bash userland/apps86/build.sh
    bash userland/desk89/build.sh
    bash userland/web/build.sh
    python3 controller/release/v2/art/linux_covers.py --desk
    bash controller/release/v2/installer.sh

The V2 build regenerates the tangUX packages and catalog. Compare
the output to the INSTALL.TLX digest above. Earlier CP66 comparisons
predate the path mappings.
