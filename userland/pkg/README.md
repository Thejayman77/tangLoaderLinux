# Packages

Run these commands on tangUX. The starter catalog and compressed programs
are on SD, so the board needs neither a network nor a running Mac.

    pkg list
    pkg install guess
    guess
    pkg verify guess
    pkg remove guess

The optional commands are `cal` (current month or `cal 2 2028`), `guess`
(a number game, blank input quits) and `mandel` (an ASCII fractal).
Also available are `sysinfo` for system status, `life 60` for 60 generations
of Conway’s Game of Life, and [vidtest](VIDEO.md) for live HDMI comparison.
Use [web](../web/README.md) to read static HTTP and HTTPS pages. CP82 adds Spark, Code Desk, Pulse and IRC Chat. See [the launcher guide](../../CHECKPOINT82.md). Removing a standalone command
leaves the examples in `lab` intact. The system entries fm, lua, ssh and
scp can be verified but cannot be removed or upgraded by pkg.

## Application Center and SD updates

Use `center` for the [keyboard interface](../../CHECKPOINT86.md).
The protected center command and the optional bbs package require
`bash userland/apps86/build.sh` before generating the catalog.
Build [Usenet Reader](../../CHECKPOINT88.md) with
`bash userland/news88/build.sh` as well. The optional package is called
`news`. Run `news` and type a group name or choose a number.

Run `pkg update NAME` for an installed optional command. A trusted SD
catalog upgrade must retain the old index as repo/index.previous and
stage the new gzip file and index. The update checks for a different version
and the exact old digest, verifies the new payload and replaces the managed
file by rename. A modified installation is left alone. The app does
not query an online repository. The existing --expand process only appends
entries and should only be used with a matching base installation.

Build [lil'Desk and Network Files](../../CHECKPOINT89.md) with
`bash userland/desk89/build.sh` before generating the catalog. Install
`desk`, `share`, `vault` and `haul` individually with pkg. Network Files uses
the paired development computer running `userland/desk89/share-mac`.

## Download a known package

`pkg get NAME URL` installs an available optional package from a raw
executable served over HTTP or HTTPS. The local catalog must already
contain its SHA-256. A mismatched download is discarded before it can run.
Use the uncompressed file, not the .gz archive. The local offline copy is
unchanged. Use `pkg install NAME` when offline.

## Storage and trust

The catalog in /usr/tl59/lil/repo/index records a name, kind, version,
SHA-256 of the executable and description. Each optional package is a
single gzip-compressed command. Installation expands it into a temporary
file on ext4, checks its hash, links it under lil/installed, then adds a
relative link to /usr/tl59. A conflicting command blocks installation.
Removal checks the target and content before deleting the managed files.
A power loss between steps can leave an orphan. Inspect conflicting
paths before repairing them. No automatic replacement or dependency solver.

The catalog and payloads come together over the paired SSH connection on
an existing installation. SHA-256 checks integrity against that local
catalog. Only install trusted builds. There is no online repository,
signature service or arbitrary remote installer.

## Development

Build the native display tool with `bash userland/pkg/build.sh` and the browser with `bash userland/web/build.sh`.
Run `bash userland/apps82/build.sh` with the CP50 TLS libraries for the CP82 commands.
Use `python3 -B userland/pkg/check-video.py` for the short keyboard check.
Run `python3 -B userland/pkg/test.py` from the repository root after the
app builds. This uses a disposable directory and the host shell and Lua.
The [app bundle](../apps/README.md) includes pkg on a fresh staging run.
For a paired Phase 1 board with SCP already installed, use the matching
local app binaries and run `python3 -B userland/pkg/deploy.py` once.
The deployment refuses to replace an existing catalog. For a full app
rollback, remove optional packages first. Never package pairing keys.

To append new entries on a paired unit, use
`python3 -B userland/pkg/deploy.py --expand`. This compares existing rows
and payloads, adds missing files, and replaces the index last. It retains
index.previous. Use the original build files for all existing entries.
