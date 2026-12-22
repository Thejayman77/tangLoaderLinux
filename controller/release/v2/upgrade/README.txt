Internal guest upgrade for the clean CP59 layout. Spare S3 only.
Keep Unit 1 intact. Never run Set up Linux on an existing installation.
Make a complete offline backup of the card and keep the old controller
firmware, core and bundles together. Verify the ZIP against the trusted
release checksums. Use a trusted FAT32 USB stick. Copy LILV2 to its root.
Use one local console with no concurrent installs or remote sessions.

In the original Linux shell
    usb mount
    sh /mnt/usb/LILV2/UPDATE.SH check
    sh /mnt/usb/LILV2/UPDATE.SH apply
    sh /usr/.lil-v2/update.sh status
    cd /
    usb eject

Stop on any error. The original eject command is available as
    sh /usr/.lil-v2/old/usr/bin/usb eject

Save and exit with F12. Use the matching CP97 boot set for the next
launch. Firmware, FPGA core, FAT files, menus and binding are separate.
Preserve custom artwork and APPS.TSV. Do not boot a mixture of versions.

Recovery from the local shell
    cd /
    sh /usr/.lil-v2/update.sh rollback

Save and exit. Restore the old boot set before starting Linux again.
Keep the journal private. It retains all retired apps including pairing
keys. Reapplying over the journal is blocked. For unexpected local edits
or a failed boot, use the complete offline backup. This tool assumes the
standard single writable Linux root with intact utilities. It checks the
stock regular files and target paths. It is not a filesystem repair tool.

If the app launcher or its shell link is missing, the login session
uses /bin/sh and the standard system path. The base system must boot.
If the app directory disappears entirely, rollback can still restore
the five system files. Keep the journal for manual recovery in that case.

After successful rollback, boot the original set and verify your files.
Back up any retired apps or keys you need. From the local console run

    sh /usr/.lil-v2/update.sh status
    sh /usr/.lil-v2/update.sh discard

Type DISCARD only if you intend to remove the whole journal, including
retired private keys and custom files. This unlinks files and does not
securely erase flash or remove backups. Repeat check before upgrading again.
