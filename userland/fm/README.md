# Tang Files

Run from the repository root with the prepared RV32 musl toolchain.

    python3 userland/fm/test.py
    bash userland/fm/build.sh
    python3 userland/fm/serve.py

Use the printed command at Unit 1's Linux prompt. The trial downloads a
temporary binary to RAM, checks the build hash and removes the binary on
exit. It does not install a package. File edits and copies persist normally.

The console needs 128 columns and 32 rows. Start with the current directory
on the left and /mnt on the right, or pass two directory paths to fm.

- Up/Down and Home/End select. Tab or Left/Right changes panes. Enter
  opens a directory or views a regular file. Backspace goes up.
- / finds a name prefix. g refreshes both lists. v runs less, a runs Nano.
- c copies a regular file to the opposite pane. n creates a directory.
  r renames without replacing. d permanently deletes a file or empty
  directory after confirmation. Failed copies may leave partial files.
- m mounts read-only. e ejects. To write, eject first, then w and y.
  q exits without ejecting. F12 belongs to the loader.

Each pane holds up to 1,024 entries or 32 KiB of names. A partial list is
marked. Display is ASCII. Avoid changing files with ambiguous names.
The host smoke test covers local file operations and terminal restoration.
The board's USB helper, Nano and less require a physical trial.
