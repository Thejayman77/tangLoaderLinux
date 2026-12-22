# Local RV32 shell bundle

Run `bash userland/build.sh` from the project root on the development Mac after creating the first-boot reference bundle and the fit4 simulation sources. Requires the local T-Head GCC toolchain (or set CROSS_COMPILE), Verilator, GNU make, Python 3, uv, tic, fdtput, curl and shasum. Use a fresh .work/userland directory when changing compilers. Source archives and generated files stay under .work. Zig supplies Linux headers only. The compiler driver uses musl and static RV32IMA binaries. The RV32IM compiler support library supplies arithmetic routines using the same ILP32 calling convention.

The reference kernel header and original embedded archive stay intact. The device tree points at a second uncompressed newc archive starting at 0x40200000, after the kernel footprint. The original BusyBox continues to provide init, getty and the shell. A second BusyBox supplies selected tools via explicit symlinks. Nano is a small, single-byte ncurses build. The tl128 terminal entry advertises the implemented cursor and erase operations. There is no color, reverse video or alternate screen. Files under /tmp are volatile.

`python3 userland/package.py` repacks existing binaries. `bash userland/test.sh` boots the payload in the CPU simulator using ideal RAM and a UART model. It exercises Nano write-out, vi write-and-quit, and checks both files plus the MD5 of abc. See .work/expanded/boot.log and stats.log for console output and command injection cycles. This test does not model the physical keyboard, video scanout or controller.

The output is .work/expanded/linux.tlx for local testing. Before redistribution review the original image and tool licenses, including GPL source obligations for Nano and BusyBox. No tool here loads the board.

## Current SD distribution

See [Checkpoint 59](../CHECKPOINT59.md). The earlier RAM bundle is
historical. From the workspace root, using the prepared CP55 build,
RV32 musl toolchain, BusyBox archive, Nano, CP50 Mbed TLS libraries,
CP39 kernels and native e2fsprogs, run in a fresh .work/distro59 area.

    mkdir -p evidence/distro59
    bash userland/distro/busybox.sh
    bash userland/distro/root.sh
    python3 userland/distro/guard_test.py
    python3 userland/distro/install_test.py
    bash userland/distro/virt.sh
    bash userland/distro/sim.sh

The last two use the CP47 virt kernel and the CP55 synthetic USB setup
respectively. The host tests require QEMU, OpenSSL and Verilator. The
installer test uses a temporary sparse disk, checks that a second install
is refused, then boots the saved root again. These commands use
local disk images. The optional update.py prepares the separate tools
archive for an existing Unit 1 installation. No script above flashes a
controller, changes the live root or serves private keys.
