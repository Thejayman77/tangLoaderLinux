# Watching HDMI on Unit 1

## Unit 1 result · December 16, 2026

The display stayed stable with no visible HDMI glitches throughout the
Linux tests at 1024×600. The earlier [640×480 trial](../../CHECKPOINT19.md)
also passed. These observations provide two Linux baselines for DOS
comparisons. No simultaneous DOS run or hardware underrun measurement was
reported.

## Running the comparison

Run `vidtest` on the Tang keyboard, with the same monitor, cable, power
and input used for DOS. If the SSH foreground command is running, stop
it with Ctrl+C first. An SSH terminal renders on the Mac.

The automatic pass holds each phase for about five seconds, then prints
work counts and returns to the shell. Press a number to hold that load,
A to restart the automatic pass, or Q or Esc to leave. A file read already
in progress must return before the next key can be handled.

| Key | Linux workload | DOS VIDTEST.COM comparison |
| --- | --- | --- |
| 1 | Static edges, blank field, alternating characters and density bands | Idle |
| 2 | Repeated 64 KiB memory copies, same image | Conventional memory copy |
| 3 | Repeated writes of the same terminal picture | Rewrite VGA image |
| 4 | 4 KiB reads from the installed BusyBox file on SD | Reads from BIOS drive 80h |
| 5 | Optional second regular file, e.g. `vidtest /mnt/usb/TL78TEST.BIN` after mounting | Reads from BIOS drive 81h |
| 6 | Moving ASCII road and hills | Extra Linux motion check |

The standard run skips 5. The optional file must already exist, be mounted
and have at least 4096 bytes. The test opens files read-only. It attempts
direct I/O and labels buffered reads, which may hit the cache. No raw disk
access, USB mount, clock changes, video mode switch or firmware update.

Watch the blank field for speckles, the border for shifts and the whole
picture for intermittent lines, whiteouts or blackouts. Only the status
line should change during phases 1–4 and optional 5. A 6 redraw can show a
partially updated scene. Note the phase, visible symptom and whether it
continues when switching back to 1. Compare with the corresponding DOS
key and note DOS UNR/S if available.

Linux uses its 128×32 text terminal at 1024×600. DOS VIDTEST uses mode
13h indexed graphics and has a hardware underrun counter. Linux's counts
are completed work, not measured HDMI refreshes or underruns. A clean
run compares symptoms only. It cannot clear the DOS video pipeline.
