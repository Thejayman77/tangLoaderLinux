from pathlib import Path
import subprocess as sp,os,time,select
os.chdir('.work/root41')
with open("test.img","xb") as f:f.truncate(16<<30)
for name in ['INSTALL','TLRW']:
 init=Path(name+'.cpio')
 cmd=['qemu-system-riscv32','-M','virt','-m','16M','-smp','1','-nographic','-monitor','none','-no-reboot','-kernel','../rw39/virt/Image','-append','console=ttyS0 earlycon=uart8250,mmio,0x10000000 mem=8M initrd=0x80900000,'+str(init.stat().st_size),'-drive','if=none,id=drive0,format=raw,file=test.img','-device','virtio-blk-device,drive=drive0','-device','loader,file='+str(init)+',addr=0x80900000,force-raw=on']
 with sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.STDOUT) as p:
  try:
   log=b'';sent=False
   while select.select([p.stdout],[],[],25)[0]:
    data=os.read(p.stdout.fileno(),4096)
    assert data
    print(data.decode(errors='replace'),end='',flush=True)
    log+=data
    assert b'panic' not in log and b'stopped at' not in log
    if not sent and b'# ' in log.split(b'Linux on SD')[-1] and b'Linux on SD' in log:
     sent=True
     p.stdin.write((b'echo persistent > /root/result; ' if name=='INSTALL' else b'')+b'pwd; cat /root/result; sync; echo FINISHED; reboot -f\n');p.stdin.flush()
    if b'Restarting system' in log or b'Power down' in log:break
   assert sent and b'\npersistent' in log
  finally:p.terminate()
