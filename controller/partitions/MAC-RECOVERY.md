# Unit 1 emergency partition-table recovery

Use only for the original Unit 1 card after a confirmed sector-zero failure. The file restores the old MBR, including the DOS partition entry. It hides any newly added partition. It cannot repair filesystems or recover overwritten data. If the card is failing, stop and image it before attempting repair.

Power the unit off. Connect the original card to a Mac reader. Decline any initialization prompt. Identify the removable whole disk by comparing `diskutil list external physical` before and after insertion. Confirm the card identity, 64,021,856,256 bytes and 512-byte sectors with `diskutil info`. If uncertain, stop. The example uses a placeholder that must be replaced with the verified whole disk number. Never use an internal disk or a partition suffix.

Verify the backup in Terminal.

```sh
cd "$HOME/Documents/tangLoader-backups/Unit1-20261214"
wc -c original-mbr.bin
shasum -a 256 original-mbr.bin
cmp original-mbr.bin live-before.bin
```

Expect 512 bytes, SHA-256 `188b7eea835e99f35b0f8993d454a080a6cadcf5b29e674e20c6c80672de3c0b` and no differences. Replace N below with the verified disk number. Unmount and preserve the current sector first. Use a new folder for each attempt.

```sh
diskutil info /dev/diskN
diskutil unmountDisk /dev/diskN
sudo dd if=/dev/rdiskN of=before-recovery.bin bs=512 count=1
cmp before-recovery.bin original-mbr.bin
```

If identical, skip the write. If different, review the current table. Stop if the read failed or the table reflects other intentional changes. Only after confirming the target and approving the overwrite, restore exactly one sector, read it back, compare and eject. Stop on any failure.

```sh
sudo dd if=original-mbr.bin of=/dev/rdiskN bs=512 count=1 conv=notrunc &&
sync &&
sudo dd if=/dev/rdiskN of=after-recovery.bin bs=512 count=1 &&
cmp original-mbr.bin after-recovery.bin &&
diskutil eject /dev/diskN
```

Reconnect and verify the partition map before returning the card to the Nano.
