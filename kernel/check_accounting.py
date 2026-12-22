"""Negative boot from a copy of the simulation DT. Never change the boot bundle."""
import subprocess as sp
import shutil
from pathlib import Path

d=Path('.work/cardwrite')
neg=d.with_name('accounting35')
neg.mkdir(exist_ok=True)
for name in ['Image','probe.dtb','opensbi.bin.tangnano20k']:
    shutil.copy(d/name,neg/name)
dt=neg/'probe.dtb'
args=sp.check_output(['fdtget',dt,'/chosen','bootargs'],text=True).strip()
assert args.endswith(' bdev_allow_write_mounted=0')
sp.run(['fdtput','-t','s',dt,'/chosen','bootargs',args[:-1]+'1'],check=True)
with sp.Popen([(d/'obj_dir/Vcpu').resolve()],cwd=neg,stdout=sp.PIPE,stderr=sp.STDOUT) as p:
    data=bytearray()
    try:
        while b'/ # ' not in data and len(data)<65536:
            c=p.stdout.read(1)
            if not c: break
            data.extend(c)
    finally:
        if p.poll() is None: p.terminate()
(neg/'console.log').write_bytes(data)
assert b'/ # ' in data and b'tlcard: writer accounting disabled, refusing writable grant' in data
print('PASS kernel with writer accounting disabled refused the A5 disk and reached the shell')
