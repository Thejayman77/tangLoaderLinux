"""Inject only into the simulated LiteUART, after reaching the shell."""
from pathlib import Path
import subprocess
d=Path('.work/net46')
s=(d/'boot.cpp').read_text()
assert s.count('card.save=true;')==1
s=s.replace('card.save=true;',r'''static unsigned step=0;
    if(step++==0) {rx=". /dev/net; cat /dev/resolv.conf; ifconfig tl0; wget --help\r";pending|=2;}
    else card.save=true;''')
(d/'boot.cpp').write_text(s)
subprocess.run(['make','-C','obj_dir','-f','Vcpu.mk','-j1','Vcpu'],cwd=d,check=True)
with open('evidence/net46/console.log','wb') as f,open('evidence/net46/console.stats','wb') as err:
 subprocess.run(['obj_dir/Vcpu'],cwd=d,stdout=f,stderr=err,check=True,timeout=450)
