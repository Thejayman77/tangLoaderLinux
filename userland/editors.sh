#!/bin/bash
set -eu
source userland/env.sh
gcc=${cross}gcc
hdr="$base/zig/ziglang/lib/libc/include"
libgcc=$("$gcc" -march=rv32im -mabi=ilp32 -print-libgcc-file-name)
cat > "$CC" <<WRAP
#!/bin/bash
set -e
pre=()
post=()
case " \$* " in
 *" -c "*|*" -r "*|*" -E "*|*" -S "*|*" -M "*|*" -MM "*|*" -nostdlib "*|*" -Wl,-r "*) ;;
 *) pre=(-static -Wl,--gc-sections,--no-relax,-z,max-page-size=4096 "$sys/lib/crt1.o" "$sys/lib/crti.o" -L"$sys/lib")
    post=(-Wl,--start-group "$sys/lib/libc.a" "$libgcc" -Wl,--end-group "$sys/lib/crtn.o");;
esac
exec "$gcc" -march=rv32ima -mabi=ilp32 -nostdinc -isystem "$sys/include" -isystem "$("$gcc" -print-file-name=include)" -idirafter "$hdr/riscv-linux-any" -idirafter "$hdr/any-linux-any" -D__linux__ -D__linux -Dlinux -D__unix__ -D__unix -Dunix -Os -fno-stack-protector -ffunction-sections -fdata-sections -fno-pie -msmall-data-limit=0 -nostdlib "\${pre[@]}" "\$@" "\${post[@]}"
WRAP
chmod +x "$CC"
cd "$base/src/ncurses-6.5"
export PKG_CONFIG=false
target="--build=$(sh config.guess) --host=riscv32-linux-musl"
./configure $target --prefix="$sys" --with-build-cc=cc --without-shared --with-normal --without-debug --without-ada --without-cxx --without-cxx-binding --without-manpages --without-progs --without-tests --disable-widec --with-default-terminfo-dir=/usr/share/terminfo --with-terminfo-dirs=/usr/share/terminfo
make -j6 libs
make install.includes install.libs
cd "$base/src/nano-8.4"
gl_cv_func_strcasecmp_works=yes CPPFLAGS="-I$sys/include/ncurses" CFLAGS=-Os ./configure -C $target --enable-tiny --disable-nls --disable-utf8 --disable-libmagic
make -j6
"$STRIP" -s src/nano -o "$base/nano"
