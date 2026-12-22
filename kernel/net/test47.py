import os,ssl,subprocess as sp,select,time,socket,threading,struct
from pathlib import Path
os.chdir('.work/virt47')
ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
ctx.load_cert_chain('leaf.crt','leaf.key')
srv=socket.socket()
srv.bind(('127.0.0.1',0));srv.listen()
def serve():
 while True:
    conn,_=srv.accept()
    def handle(conn):
        try:
            with ctx.wrap_socket(conn,server_side=True) as c:
                request=c.recv(2048)
                if request.startswith(b'GET /stall '):
                    c.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: 8\r\n\r\na')
                    time.sleep(5)
                elif request.startswith(b'GET /slow '):
                    c.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\n')
                    for i in range(4):
                        time.sleep(.85)
                        c.sendall(b'x')
                elif request.startswith(b'GET / '):
                    c.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: 32768\r\n\r\n'+bytes(range(256))*128)
        except OSError:pass
    threading.Thread(target=handle,args=(conn,),daemon=True).start()
threading.Thread(target=serve,daemon=True).start()
data=Path('../net47/Image').read_bytes()
init=data[data.index(b'07070100000001000041ED'):].replace(b'/dev/tlcard\0',b'/dev/vda'+bytes(4))
Path('init.cpio').write_bytes(init)
cmd=['qemu-system-riscv32','-M','virt','-m','16M','-smp','1','-nographic','-monitor','none','-no-reboot','-kernel','result/arch/riscv/boot/Image','-append','console=ttyS0 earlycon=uart8250,mmio,0x10000000 mem=8M initrd=0x80900000,'+str(len(init)),'-drive','if=none,id=drive0,format=raw,file=test.img','-device','virtio-blk-device,drive=drive0','-device','loader,file=init.cpio,addr=0x80900000,force-raw=on','-netdev','user,restrict=on,id=n'+f',guestfwd=tcp:10.0.2.100:443-cmd:/usr/bin/nc 127.0.0.1 {srv.getsockname()[1]}','-device','virtio-net-device,netdev=n']
with sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.STDOUT) as p:
 try:
    def prompt():
        log=b''
        while select.select([p.stdout],[],[],35)[0]:
            b=os.read(p.stdout.fileno(),4096)
            if not b:break
            log+=b
            print(b.decode(errors='replace'),end='',flush=True)
            if log.endswith(b'# '):return log
            if b'Kernel panic' in log or b'SD startup stopped' in log:break
        raise ValueError('no prompt')
    def run(s):
        if os.getenv('TEST48')=='1' and s.startswith('https '):
            s='./https48 '+s[6:]
        p.stdin.write(s.encode()+b'\r');p.stdin.flush()
        return prompt()
    boot=prompt()
    if os.environ.get('TEST_BAD')=='1':
        assert b'Network package missing or invalid' in boot
        assert b'No such file' in run('ls /usr/tlnet47')
        raise SystemExit(0)
    run('date -s @'+str(int(time.time()))+'; /usr/tlnet47/busybox ifconfig eth0 10.0.2.15 netmask 255.255.255.0 up; cat /proc/net/dev')
    a=run('https https://good.test/ untrusted')
    run('cp testroots /usr/tlnet47/roots')
    b=run('https https://wrong.test/ wrong')
    run('date -s @'+str(int(time.time())+3*86400))
    expired=run('https https://good.test/ expired')
    assert b'verify 1)' in expired
    run('date -s @'+str(int(time.time())))
    c=run('https https://good.test/ good && sha256sum good')
    if os.getenv('TEST48')=='1':
        slow=run('https https://good.test/slow slow && cat slow')
        assert b'xxxx' in slow
        stalled=run('https https://good.test/stall stalled')
        assert b'timed out while reading HTTP body' in stalled
        assert b'No such file' in run('ls stalled')
    run('ls -l; head -3 /proc/meminfo')
    assert b'verify 8)' in a and b'verify 4)' in b and b'e11360251d1173650cdcd20f111d8f1ca2e412f572e8b36a4dc067121c1799b8' in c
 finally:
    p.terminate();p.wait()
