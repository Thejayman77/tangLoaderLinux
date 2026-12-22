# tangLoaderLinux

tangUX is a Linux-based system for tangLoader (Sipeed Tang Nano 20K
with an ESP32-S3 controller). It runs a 32-bit RISC-V Linux 6.12 on a LiteX
VexRiscv SoC in the Nano's FPGA, with an HDMI text console, USB keyboard and
mouse, storage on its own microSD partition, networking through the
controller, and a small set of apps: a text web browser, IRC, a BBS
terminal, a Usenet reader, a file manager, Lua with a code editor, a system
monitor, games and an application center.

tangLoader is an independent project. Neither Sipeed nor the Linux Foundation
is affiliated with or endorses it. Linux® is the registered trademark of
Linus Torvalds in the U.S. and other countries.

Users install tangUX from the tangLoader release pack; see its
`docs/INSTALL.txt`. This repository holds the sources and build scripts.

## Layout

| Folder | Contents |
|---|---|
| `gateware/linux-v2` | The Linux core's complete Gowin project (`build.sh` makes `Linux.tlc`). `SOURCES.tsv` names the origin of every input. |
| `rtl/` | The core's own Verilog: terminal, keyboard, card and network windows, boot loader. |
| `boot/` | The FPGA boot ROM that streams the kernel from the card. |
| `kernel/` | Kernel drivers and build scripts. `kernel/release-v2/normal` is the shipped normal-boot kernel as a patch on Linux 6.12 plus its configuration. |
| `kernel/root/` | The installer and the root filesystem image. |
| `userland/` | Apps and the build recipes for BusyBox, nano, Dropbear, Lua and the TLS client. |
| `controller/release/` | Builders and checks for the release kit; `v2/REPRODUCE.md` lists how each shipped file is rebuilt and verified. |
| `tools/` | Bundle packing, gateware checks and pinned upstream references. |

## Building

The release files are reproducible from these sources:
`controller/release/v2/REPRODUCE.md` gives the command and result for each.
Builds need Gowin V1.9.12.04, an RV32 musl cross toolchain, ESP-IDF 6.0.2
for the controller, QEMU for the kernel build VM, and the pinned upstream
archives listed in the recipes (Linux 6.12, musl 1.2.5, BusyBox 1.37.0,
nano 8.4, ncurses 6.5, e2fsprogs 1.47.2, Lua 5.5.1, Dropbear 2026.95).
The controller firmware itself lives in the tangLoader repository.

## Third-party software

The CPU and SoC come from LiteX (BSD-2-Clause) and VexRiscv (MIT). The
guest runs Sipeed's reference OpenSBI build (BSD-2-Clause). The Linux
kernel, BusyBox, GNU nano and e2fsprogs are GPL; their corresponding source
is published with each release. Other components keep their own licenses;
see the release pack's `notices/`.

## License

GPL-3.0-or-later for original project code, GPL-2.0-only for code compiled into the Linux kernel, and each third-party component under its own license. See LICENSING.txt.
