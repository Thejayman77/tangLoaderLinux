TangLoader V2 · Linux integration 97 · internal S3 candidate

Keep Unit 1 on its working firmware. Use a separate test S3, E601 menu and backed-up
spare card. This firmware can write partition tables. Never flash it as
a factory image. The P4 and the new menu bitstream are separate work.

Verify SHA256SUMS in the extracted directory. Follow CARD-PREP.md. Copy
sd/ into the FAT32 partition, keeping the directory layout. Stop on
conflicts. The loader must have the matching Linux.tlc installed once
in a free slot and the controller application installed via S3 OTA.
Leave FPGA boot flash alone. Review the partition backup and geometry
before creating slot 3. Set up Linux on the local screen only. Confirm
only on a disposable Linux partition. This erases all 16 GiB of slot 3.
After setup, check Start Linux, launch Web Browser and quit, then check
F12 save and exit after creating a file. Verify persistence after reboot.
The Mac pairing files are intentionally absent. SSH client and SCP are
included. SSH hosting and Network Files require separate pairing.

Optional DOS shortcuts
  Assign the compatible DOS core to system DOSPGA and select Main.
  Shortcuts follow Main, including after a change of slot or a rollback.
  Uploading another build by itself leaves an existing Main in place.
  Use cores with the DOSPGA shell and OUT E0h return support.
  Put your own games under C:\GAMES. Copy optional/TL91.COM to C:\.
  On a fresh DOSPGA image that has only AUTOEXEC.BAT, copy optional/HOOK.TXT
  to C:\FDAUTO.BAT and append CALL C:\FDAUTO.BAT to AUTOEXEC.BAT.
  If your existing setup already starts FDAUTO.BAT, append the line from
  optional/HOOK.TXT to that file instead. Keep the original startup lines
  and DOS line endings. Do not append twice.
  In Applications on the web, scan GAMES, add programs and save.
  Start DOS remains available. No games are included.

Hardware acceptance, pairing setup, source and license review are pending.
Do not publish this package.

DOS shortcuts check executable headers at scan and launch. Windows programs and recognized DOS extenders are excluded. Compatibility still depends on the game.
