from pathlib import Path
import json
p=Path('boot.cpp')
counter='cat /sys/class/net/tl0/drive'
cmds=['echo scan > /sys/class/net/tl0/drive','cat /sys/block/tlusb/ro','mkdir -p /mnt/usb']
for extra in ('',',tl_fastdir'):
    if extra: cmds+=['echo detach > /sys/class/net/tl0/drive','echo scan > /sys/class/net/tl0/drive']
    cmds+=['echo mode '+('3' if extra else '2')+' > /sys/class/net/tl0/drive','mount -t vfat -o ro,nodev,nosuid,noexec'+extra+' /dev/tlusb1 /mnt/usb',
           'grep tlusb /proc/mounts',counter,'ls -l /mnt/usb/games',counter,
           'cat /mnt/usb/games/d1/note.txt','sha256sum /mnt/usb/games/d1/pair.bin','cat /sys/class/net/tl0/drive_stats','umount /mnt/usb']
cmds+=['echo detach > /sys/class/net/tl0/drive']
s=p.read_text().replace('card.save=true;', '''static unsigned step;
const char *cmds[]={'''+','.join(json.dumps(c+'\r') for c in cmds)+'''};
if(step<sizeof cmds/sizeof *cmds){rx=cmds[step++];pending|=2;}else card.save=true;''')
p.write_text(s)
