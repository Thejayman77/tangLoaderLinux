# Preparing a card for Linux

These notes describe the historical offline CP66 build. For V2, follow
`docs/LINUX.txt` in the tangLoader download.

## New cards

For a new build, prepare a blank SDHC or SDXC card before closing the case.
Use a 32 GB or larger card with an MBR partition table. An example that
fits the loader's metadata backup budget is an 8 GiB primary FAT32 partition
in slot 1, starting at 4 MiB, with 32 KiB clusters and two mirrored FATs.
Leave at least 16 GiB of contiguous unallocated space after it, starting on
a 4 MiB boundary. Leave slot 3 empty. Slot 2 is reserved for optional ROMs.

With that example, the first FAT32 partition covers sectors 8192–16785407.
The proposed Linux partition covers sectors 16785408–50339839. No one
needs to enter these numbers into the loader.

## Existing cards

Use **Board → Linux storage → Inspect SD card** from the main menu.
This reads the layout. A card with a single full-size FAT32 partition
can have plenty of free file space and still have no partition space.
The loader leaves it alone. GPT and exFAT cards are unsupported. Use a
separately prepared card if needed. Preserve any wanted data before
preparing a card. Never delete a partition to make the preview succeed.

## After review, on a fresh test unit

1. Inspect and download the original MBR. Back up card metadata, save the
   archive, then select the downloaded archive for verification. Keep both
   files off the card. The archive excludes ordinary file contents.
2. Review the edge scan. Only the first and last MiB are sampled. Stop if
   you need any old contents. The loader refuses recognized signatures.
3. Select the original MBR and confirm creation only after checking the
   proposed range. Keep power connected. After a lost reply use **Check
   last card operation** and Inspect. Never resubmit blindly.
4. Reinspect, check DOS, and refresh the backup. Creating the entry
   leaves its contents intact. Installing Linux is a separate destructive
   step with local TV confirmation. The installer still requires a blank
   first 4 KiB for a new setup. A nonzero header can block installation
   even if partition creation succeeded.

The backup requires mirrored FATs and room for the MBR, reserved sectors,
both FATs and the root directory within 8192 sectors. Larger metadata
layouts can pass the geometry preview and still be refused at backup.
