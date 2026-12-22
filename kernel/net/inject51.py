from pathlib import Path
import json
p=Path('boot.cpp')
cmds=['echo scan > /sys/class/net/tl0/drive','cat /sys/block/tlusb/ro','mkdir -p /mnt/usb','mount -t vfat -o ro,nodev,nosuid,noexec /dev/tlusb1 /mnt/usb','cat /mnt/usb/note.txt','cp /mnt/usb/note.txt /root/read51','cat /root/read51','umount /mnt/usb','echo detach > /sys/class/net/tl0/drive']
s=p.read_text().replace('card.save=true;', '''static unsigned step;
const char *cmds[]={'''+','.join(json.dumps(c+'\r') for c in cmds)+'''};
if(step<sizeof cmds/sizeof *cmds){rx=cmds[step++];pending|=2;}else card.save=true;''')
p.write_text(s)
