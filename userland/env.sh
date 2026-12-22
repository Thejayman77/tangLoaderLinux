root="$PWD"
base="$root/.work/userland"
cross=${CROSS_COMPILE:-$HOME/bouffalo/toolchain_gcc_t-head_macos/bin/riscv64-unknown-elf-}
sys="$base/sys"
export PATH="$base/bin:$PATH"
export LC_ALL=C
export AR="${cross}ar" RANLIB="${cross}ranlib" STRIP="${cross}strip" NM="${cross}nm"
export CC="$base/bin/rv32-gcc"
export HOSTCC=cc BUILD_CC=cc
mkdir -p "$sys" "$base/bin"
