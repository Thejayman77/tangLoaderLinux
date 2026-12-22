See [pilot 46](PILOT.md) for the integrated build. The notes below describe the earlier offline experiment.

# Handheld networking prototype

The FF12 test with linux-menu44 confirmed a Linux boot and a successful
read of a saved file. The existing kernel
has CONFIG_NET disabled. Nothing here updates the board.

## Offline results

The [RV32 run](../../evidence/net45/boot.log) transferred 16 KiB of
checked data over IPv4 TCP loopback before starting init on the simulated
ext4 root. MemAvailable during rcS was 1,664 KiB versus 2,948 KiB in
[FF12](../../evidence/boot43/boot.log). These are boot snapshots, with
different cache states. The kernel reservation grew from 2,848,304 bytes
to 3,937,056 bytes. The simulation moves the initramfs to 0x403d0000
and updates both DT bounds. The installed bundle's 3 MiB offset is too
small. A new bundle needs new length and digest pins.

The [packet bench](../../evidence/net45/port.log) tests a separate RTL
prototype. It does not connect to the kernel yet. The FF12 route left
533 logic clusters and 13 block RAMs. Actual fit and timing with networking
remain open.

## Reproduce from the project root

Uses the local 6.12 source disk, RV32 compiler, sparse root and CP43
simulator. No controller or SD access.

    mkdir -p .work/net45/result evidence/net45
    bash kernel/build45.sh >evidence/net45/kernel.log 2>&1
    tar -xf .work/net45/out.raw -C .work/net45/result
    python3 kernel/net/bench.py
    verilator --lint-only -Wall rtl/net_port.sv
    iverilog -g2012 -s net_port_tb -o .work/net45/test rtl/net_port.sv sim/net_port_tb.sv
    vvp .work/net45/test

## Proposed link

Reuse the S3's existing Wi-Fi station and give Linux a point-to-point
IPv4 interface. Keep the keyboard, UART and loader available offline.
Use outbound translation on the S3. No remote console or new inbound
services. A first download should fetch a known file to /root and
compare its digest. HTTPS and certificate storage need their own RAM
measurements.

Use short transfers of up to 512 bytes through the existing shell buffer
under the controller's ops lock. Pause servicing packets during the menu
and save sequence. Enable only after a verified normal Linux launch.
The packet buffer has one slot per direction. Host samples length high/low/high,
retries if the high byte changes, and acknowledges only after copying
a complete packet. Serialize ownership changes and
reconcile lost acknowledgements before reuse. The packet RAMs are separate
from the SD sector buffer. Reserve a distinct guest register window and
check that network requests cannot strobe SD commands before integration.
