# Unit 1 native Linux root

The Nano runs the kernel and mounts slot 3 as /dev/tlcard, with the journal
enabled and ordered data. The initial RAM filesystem contains only a small
PID 1 for a normal boot. It moves devtmpfs to the new mount and starts
/sbin/init from ext4. The interactive session starts in /root. Files in
/tmp still go to RAM and disappear on reboot.

## Local build

These scripts use the existing RV32 compiler, the CP39 ext4 kernels and the
CP35 userland overlay. From the workspace root, use a fresh .work/root41
directory for a new disk. Build the filesystem once with

    python3 kernel/root/tree.py
    bash kernel/root/format.sh
    python3 kernel/root/pack.py

Keep root.ext4, its map and both TLX files together. A new filesystem has
a new UUID. Rebuilding the installer for an existing installation would
invalidate the controller's UUID pin. pack.py writes only the allocated
blocks to a compact stream. It encodes zero blocks explicitly and places
block zero last. The installer syncs every 128 blocks, invalidates cached
pages and compares a sample after each sync. The other partition contents
and free data blocks are outside the install stream. This is not a secure
erase. Interrupting the install could leave an incomplete filesystem.

## Simulation

    python3 kernel/root/test.py
    bash kernel/root/vex.sh
    python3 kernel/root/check_release.py

The first test uses a new, sparse test.img. It installs and boots twice
on RV32 virtio. The second uses the normal Nano bundle with a VexRiscv CPU,
the card RTL and a private in-memory write overlay. It starts a save at the
prompt. The last step applies that overlay to a local sparse copy and runs
a forced e2fsck check on the copy. No test addresses hardware.

## Controller

tools/root41.sh builds the isolated ESP-IDF firmware. The trial uses core
slot 14 and the existing ROMS/ARCADE staging directory. INSTALL.TLX is
one-time provisioning only. TLRW.TLX is the normal launch target including
Reset game and reboot. CHECK.TLX is selected by the controller for an
unclean session. The controller requires the exact card CID, native
partition table, core and pinned bundles. The installer additionally
requires both original sector fingerprints and absence of an ext superblock.
The normal boot requires the installed UUID. The isolated build's compiled
pins and temporary staging paths are specific to this trial.
