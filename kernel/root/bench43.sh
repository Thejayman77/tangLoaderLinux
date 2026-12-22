#!/bin/bash
set -euo pipefail
cd .work/boot43
mkdir -p "$1"
cd "$1"
ln -sf ../../root41/root.ext4 blank.ext4
cp ../../root41/vex/check_model.h .
sed 's/if(log.ends_with("~ # "))card.save=true;/if(log.ends_with("~ # ")){std::cerr<<t<<" prompt reads "<<card.reads<<" writes "<<card.writes<<"\\n";card.save=true;}/' ../../root41/vex/boot.cpp >boot.cpp
opt=()
if [ "$1" != base ]; then opt=(-DTL_FAST_READ);fi
if [ "$1" != tuned ];then cp ../../root41/vex/{Image,probe.dtb,opensbi.bin.tangnano20k} .;fi
verilator --cc --build -j 1 "${opt[@]}" --Mdir cardobj --prefix Vcard --top-module card_session ../../../rtl/card_session.sv -Wall ../../../rtl/card_port.sv ../../../rtl/card_ro.sv >card.log 2>&1
src=(../../fit4/gateware/Vex*.v)
verilator --cc --exe --build -j 1 -Wno-fatal --top-module "$(basename "${src[0]}" .v)" --prefix Vcpu -CFLAGS "-std=c++20 -I../cardobj -I../../../../sim" -LDFLAGS "../cardobj/Vcard__ALL.a" "${src[0]}" ../../cpu/pythondata_cpu_vexriscv_smp/verilog/Ram_1w_1rs_Generic.v boot.cpp >compile.log 2>&1
obj_dir/Vcpu >boot.log 2>boot.stats
grep 'prompt reads\|released at' boot.stats
