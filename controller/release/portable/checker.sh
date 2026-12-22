#!/bin/bash
# Replay the checker recipe with the cached upstream archive and local cross tools.
set -eu
umask 077
cd "$(dirname "$0")/../../.."
source userland/env.sh
stage=$(cd "$1" && pwd -P)
dest=$(mktemp -d "$root/.work/verify-checker.XXXXXX")
trap 'rc=$?; if ((rc)); then tail -55 "$dest/build.log"; fi; rm -rf "$dest"' EXIT
cd "$dest"
unzip -p "$stage/guest-source-review.zip" upstream/e2fsprogs-1.47.2.tar.xz > src.tar.xz
unzip -p "$stage/guest-source-review.zip" recipes/kernel/checker_build.sh | cmp - "$root/kernel/checker_build.sh"
sed -n '/^echo .*src.tar.xz/,$p' "$root/kernel/checker_build.sh" > build.sh
test -s build.sh
( source build.sh ) >build.log 2>&1
cmp e2fsck "$root/.work/rw38/e2fsck"
echo 'MATCH e2fsck'
