#!/bin/bash
# Reuse the CP55 synthetic FAT32 stick, guest and simulated transport.
set -euo pipefail
cd .work/distro59
cp ../usb55/{Image,opensbi.bin.tangnano20k,probe.dtb,net_echo.h,mock.h,check_model.h} .
ln -sf ../usb55/stick.img stick.img
ln -sf root.ext4 blank.ext4
touch esp_random.h
python3 - <<'PY'
from pathlib import Path
import json
cmds=['head -3 /proc/meminfo','guide','usb mount','cat /mnt/usb/games/d1/note.txt',
      'sha256sum /mnt/usb/games/d1/pair.bin','usb status','usb eject','usb status']
s=Path('../usb55/boot.cpp').read_text()
a=s.index('const char *cmds[]=')
b=s.index('if(step<',a)
Path('boot.cpp').write_text(s[:a]+'const char *cmds[]={'+','.join(json.dumps(c+'\r') for c in cmds)+'};\n'+s[b:])
PY
sed -n '/^verilator --cc --build/,$p' ../../kernel/net/sim55.sh | sed "s/-I\.\. /-iquote.. /g" >compile.sh
bash -e compile.sh
obj_dir/Vcpu >../../evidence/distro59/sim.log 2>../../evidence/distro59/events.log
grep 'Safe to unplug' ../../evidence/distro59/sim.log
grep 'released at' ../../evidence/distro59/events.log
