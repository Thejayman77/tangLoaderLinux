set -eu
mkdir -p .work/root41/vex
cd .work/root41/vex
python3 - <<'PY'
from pathlib import Path
import struct
b=Path('../TLRW.TLX').read_bytes()
i=20
for n,l in zip(['Image','probe.dtb','opensbi.bin.tangnano20k'],struct.unpack_from('<III',b,8)):
 Path(n).write_bytes(b[i:i+l])
 i+=l
assert i==len(b)
PY
ln -sf ../root.ext4 blank.ext4
cp ../../rw39/mount2/check_model.h .
sed 's/if(log.ends_with("CHECK_OK"))card.save=true;/if(log.ends_with("~ # "))card.save=true;/' ../../rw39/mount2/boot.cpp >boot.cpp
verilator --cc --build -j 2 --Mdir cardobj --prefix Vcard --top-module card_session ../../../rtl/card_session.sv -Wall ../../../rtl/card_port.sv ../../../rtl/card_ro.sv >card.log 2>&1
src=(../../fit4/gateware/Vex*.v)
verilator --cc --exe --build -j 2 -Wno-fatal --top-module "$(basename "${src[0]}" .v)" --prefix Vcpu -CFLAGS "-std=c++20 -I../cardobj -I../../../../sim" -LDFLAGS "../cardobj/Vcard__ALL.a" "${src[0]}" ../../cpu/pythondata_cpu_vexriscv_smp/verilog/Ram_1w_1rs_Generic.v boot.cpp >compile.log 2>&1
obj_dir/Vcpu >mount.log 2>mount.stats
