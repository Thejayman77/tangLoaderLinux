# Read-only simulation build

Use the existing pinned LiteX checkout, fit4 CPU, expanded editors build and first boot artifacts. The kernel comes from vanilla 6.12 with the checkout's 0021 LiteUART interrupt patch and the local block driver. This experiment reuses the earlier BusyBox archive, editor overlay and OpenSBI. It is unsuitable for distribution.

1. From the project root on the Apple Silicon build host run `bash kernel/fetch.sh` then `bash kernel/vm.sh`. This boots a temporary Alpine arm64 build guest using HVF. The three virtual disks are scratch output, read-only local inputs and the read-only source archive. No physical drives are involved.
2. Inside that guest only, run `cd / && tar xf /dev/vdb && sh /kernel/build-guest.sh`. The output tar goes to the scratch disk. After sync, exit QEMU with Ctrl-A x. The guest filesystem is volatile.
3. On the host run `mkdir -p .work/kernel/result && tar -C .work/kernel/result -xf .work/kernel/out.raw` and `bash kernel/test.sh`. The prompt transcript and cycle counts are under `.work/cardboot`. The guest compiler packages are from Alpine 3.21 and can change over time. The ext2 UUID and build timestamp can vary.

The test uses the VexRiscv CPU, ideal main memory, mocked UART and the standalone Wishbone card slave at 0xf0008000. The SPI fixture starts in block-addressed mode. It accepts CMD17 in a 2048-sector extent at LBA 1234. RETRY flips CRC bit zero once, FAULT flips it on every transfer and SLOW delays the first token by 100 ms. The three tests run alongside a normal boot. PLIC source 3 receives a sticky interrupt with write-one-to-clear acknowledgement. The actual SoC decoder, loader, shell and FAT allocation are outside this CPU harness. Run `bash tools/card_ro.sh` separately for shell arbitration.

## Offline writable simulation

Build with the same steps and the current driver. Keep the archived read-only
result separate. Extract the new scratch output into `.work/rw40/result`
instead of `.work/kernel/result`. For a fresh checkout also place the generated
1 MiB `test.ext2` in `.work/kernel/result` if no fixture is there yet.
The test reads this file once into memory. It never writes the original.
Run `bash kernel/write_test.sh` at the project root. It compares the archived
driver source, boots Linux on VexRiscv with the session RTL, and inspects
two independent filesystem snapshots in `.work/cardwrite`. Set E2FSPROGS
to an installation prefix with sbin/debugfs and sbin/e2fsck if needed.
The CP35 run used the existing CP22 fixture and exported the new kernel and
driver separately. Run `bash tools/card_session.sh` for the controller
register interface and hold/reset tests.

CP35 also builds a small accessor next to Linux 6.12's private writer
accounting flag in block/bdev.c. Refresh the input archive with
`bash kernel/send.sh` before starting the guest if using cached sources.
After the positive run, `python3 kernel/check_accounting.py` boots a copy
of its DT with the opposite option and checks the disk is refused.

## Offline maintenance feasibility (CP38)

Use CP35's writable CPU harness artifacts, the local userland compiler environment and the Mac e2fsprogs 1.47.4 prefix. Use an empty .work/rw38 directory. Run these from the project root in order.

```sh
mkdir -p .work/rw38
bash kernel/checker_build.sh
bash kernel/checker_fixture.sh
bash kernel/checker_test.sh force
bash kernel/checker_test.sh normal
bash kernel/checker_replay.sh
python3 kernel/checker_verify.py
```

The fixture script creates only a sparse regular file inside the workspace.
The replay test clones it on APFS. Simulation collects sector writes into a
private overlay. Verification creates a separate clone per case and refuses
to overwrite existing results. The CLI checker is static RV32IMA musl. The
simulated kernel needs block I/O only. Its ext2 configuration cannot mount
the proposed ext4 root. The separate Alpine script is an exploratory
comparison for a throwaway guest with e2fsprogs, e2fsprogs-extra and strace.

## CP39 inode and mounted-memory comparison

Use CP38's forced-check harness, CP35's normal userland and a fresh
.work/rw39. Run bash kernel/profile_fixture.sh and python3
kernel/profile_populate.py. The empty VexRiscv check uses .work/rw38's
Image, probe.dtb and opensbi.bin.tangnano20k copied into .work/rw39.
Run ../rw38/obj_dir/Vcpu there with stdout and stderr saved as empty.log
and empty.stats.

For the two ext4 kernels, run bash kernel/send.sh then create a sparse
32 MiB .work/rw39/out.raw with mkfile -n 32m. Boot bash kernel/vm39.sh.
Inside the scratch VM run cd / then tar xf /dev/vdb and sh /kernel/ext4_guest.sh.
After FINISHED exit QEMU and extract the tar from .work/rw39/out.raw
into .work/rw39. Verify CONFIG_VIRTIO_BLK=y in virt/.config.
The original build enabled BLK_DEV and VIRTIO_BLK in a second make
olddefconfig step. The script now requests both together.

Run bash kernel/profile_mount.sh. Save stdout of python3 kernel/profile_virt.py
empty and pop to evidence/partitions39/empty.virt and pop.virt respectively.
Use python3 kernel/profile_verify.py to check the overlay copies and
calculate I/O. The separate python3 kernel/profile_sync_test.py expects
a rebuild of userland/extra.sh copied to .work/rw39/userland/busybox.
Rebuild BusyBox before packing the next userland. The old cached build
lacks the sync applet.

## CP40 checker mailbox

Use the CP38 checker, fixtures and generated model, plus the CP39 mount
harness. Create .work/rw40/out.raw as a fresh 32 MiB sparse scratch file.
Run bash kernel/send.sh and bash kernel/vm40.sh. In the ephemeral guest
extract the input tar from /dev/vdb at / and run sh /kernel/build-guest.sh.
Exit after sync. Extract the output tar into .work/rw40/result. Run
bash kernel/maintenance.sh and python3 kernel/maintenance_verify.py.
Only the normal variant is packed. The other simulation forces all passes.
The compiled SHA-256 is a review pin. Rebuilding Linux can change the image
and fail the pin check. Do not regenerate the pin automatically.

The maintenance kernel is for raw unmounted filesystem checks. The
separate CP39 kernel still measures mounted ext4. The refreshed
kernel/write_test.sh uses the CP40 driver with the original regression DT,
where the maintenance-only sysfs attribute must be absent.
