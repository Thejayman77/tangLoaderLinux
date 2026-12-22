# Linux network pilot 46

## Using the handheld

Choose **Linux → Start Linux**. At the prompt, run the following command.
The first dot and the space both matter.

    . /dev/net

This adds the new commands to the current shell and asks the controller
for the DNS server on its current Wi-Fi network. Run `wifi` again when
that network changes. Linux sees an IPv4 point-to-point device called
`tl0`. Wi-Fi credentials stay on the S3. The console can start offline.
`cat /proc/net/dev` shows interface counters. This compact BusyBox omits
ifconfig's status display and help text.

Use `wget -T 15 -O /tmp/sample http://HOST/file` with a known HTTP URL.
This pilot does not support HTTPS. Use only non-sensitive test files.
The utilities and their resolver settings live in RAM. The original
filesystem and its installed libc are unchanged. /tmp is volatile and
small. /root is on the SD partition. Use F12 and Exit for a clean save.

## Boundaries

- [Network window](../../rtl/net_window.sv) selects a separate 32-byte
  slice at 0xf0008100. It removes the disk cycle for every address in
  that slice. The normal driver enables it with a dedicated word write.
  Hold, reset and loss of the card grant clear the packet endpoint.
- [tl0](tlnet.c) uses IPv4 without Ethernet framing. One 1,500-byte packet
  per direction is held in FPGA RAM. The controller walks at most one
  packet per direction per menu poll using chunks of at most 512 bytes.
- [S3 bridge](../../controller/net/tl_bridge.c) uses a private interface
  at 10.77.46.1/30 and translates source addresses through the current
  Wi-Fi station. Linux uses 10.77.46.2. A route overlap with this block
  prevents attachment. The pilot has no port mappings. IPv4 forwarding
  and NAPT are enabled only in the isolated ESP-IDF build.
- No guest network setup is required by the save, reboot or maintenance
  path. The controller stops packet service while the overlay is active.
  A transport failure can lose a datagram. No uncertain publish is retried.
- The test init sends UDP echo probes only in simulation. The deployed
  init sets the interface up locally and leaves traffic to the user.
  The DNS query to the controller uses a local four-byte message on
  UDP 4046. It is handled before forwarding and opens no listener.

## Rebuild from the working tree

Uses the CP43 simulation artifacts and established local toolchains.
Run from the project root, reserving a fresh output directory for a new build.

    mkdir -p .work/net46/result evidence/net46
    bash tools/net46.sh
    python3 ../gen_dev/tangLoader/tools/fs2core.py .work/net46/gateware/impl/pnr/project.fs --name "Linux SD" -o .work/net46/linux.tlc
    bash kernel/build46.sh
    tar -xf .work/net46/out.raw -C .work/net46/result
    bash userland/net46.sh
    python3 kernel/net/pack46.py
    bash kernel/net/sim46.sh
    (cd .work/net46 && obj_dir/Vcpu)
    python3 kernel/net/console46.py
    bash controller/net/test.sh
    bash tools/net46_s3.sh

Rebuilding changes bundle and firmware pins. Preserve the prior controller,
slot image and TLF43.TLX together. Do not use the installer to switch versions.
