# Guest build inputs for internal review

Apply exactly one patch in a fresh Linux 6.12 source tree with
`patch -p1 < ../normal.patch`, copy the matching configs/normal.config
to .config, then use `make ARCH=riscv LLVM=1 olddefconfig Image`.
The original builds used Alpine clang 19.1.4. Use check for e2fsck and
install for the installer. Each patch includes the LiteUART change.
The normal build also includes the network, USB and FAT changes.
The check and normal driver sources came from their build outputs.
The installer driver is reconstructed from the earlier saved version
before maintenance support. See the host comparison results in the project release notes.

SHA256SUMS covers this archive. ARTIFACTS.sha256 records separate local
kit and installed tree inputs. The device trees were decoded from the kit.
Recipes are development history, including commands intended only for
disposable virtual machines. Never run guest disk scripts on a host.

For userland see recipes/userland/build.sh, editors.sh, tls50.sh,
client50.sh, distro/busybox.sh and distro/root.sh. See also
recipes/kernel/checker_build.sh, maintenance.py and root/pack.py.
The original build layout expects .work and local tools. This collection
is not a self-contained rebuild or a public release. Remaining provenance
includes a source rebuild of the reference OpenSBI v0.8-2-ga9ce3ad binary,
compiler runtime and generated terminfo. The Sipeed reference commit and
hashes are in recipes/tools/setup.sh and reference.sha256. The board DTS in
inputs compiles to that reference DTB. The three shipping DTBs incorporate
changes and are represented separately in configs.
The S3 and FPGA have separate source trees. Review all notices and
distribution requirements before publishing.

## Reproducing the pinned inputs

* For byte comparisons, the original kernel build set neither
  KBUILD_BUILD_VERSION nor KBUILD_BUILD_TIMESTAMP globally. The temporary
  version string is empty. The archive time in configs/<mode>.epoch and
  the later final-link time in configs/<mode>.time must be applied at
  their respective steps. See recipes/controller/release/portable/rebuild.py.
* Use recipes/kernel/net/normal-start.c with -DTL_NET47 for normal init.
  The normal-only copy of root/init.c preserves CP55 diagnostic line
  numbers with #line. For installation, use the current root/init.c with
  -DINSTALL -DSETUP_REBOOT. Use check_init.c with -DTL_MAINTENANCE for
  the checker. helpers.py verifies these binaries against each boot file.
* The BusyBox banner uses the original local time in configs/busybox.time.
  userland.sh reuses installed toolchain libraries. checker.sh replays
  the e2fsprogs build with the musl alias check. These verification scripts
  run from the full project checkout with its existing build tools.
* The CA input in inputs/cert.pem is the pinned Homebrew certificate bundle. The DER store digest
  in ARTIFACTS.sha256 authenticates the build input for comparison only.
  Do not assume that a newer certificate bundle will produce the same file.
