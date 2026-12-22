import os,ssl,subprocess as sp,select,time,socket,threading,struct
from pathlib import Path
import sys
os.chdir(sys.argv[1])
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
                    time.sleep(35)
                elif request.startswith(b'GET /short '):
                    c.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: 8\r\n\r\na')
                elif request.startswith(b'GET /chunk '):
                    c.sendall(b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n3\r\nabc\r\n0\r\n\r\n')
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
data=Path('../../usb55/Image').read_bytes()
init=data[data.index(b'07070100000001000041ED'):].replace(b'/dev/tlcard\0',b'/dev/vda'+bytes(4))
Path('init.cpio').write_bytes(init)
cmd=['qemu-system-riscv32','-M','virt','-m','16M','-smp','1','-nographic','-monitor','none','-no-reboot','-kernel','../../virt47/result/arch/riscv/boot/Image','-append','console=ttyS0 earlycon=uart8250,mmio,0x10000000 mem=8M initrd=0x80900000,'+str(len(init)),'-drive','if=none,id=drive0,format=raw,file=test.img','-device','virtio-blk-device,drive=drive0','-device','loader,file=init.cpio,addr=0x80900000,force-raw=on','-netdev','user,restrict=on,id=n'+f',guestfwd=tcp:10.0.2.100:443-cmd:/usr/bin/nc 127.0.0.1 {srv.getsockname()[1]}','-device','virtio-net-device,netdev=n']
with sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.STDOUT) as p:
 try:
    def prompt():
        log=b''
        while select.select([p.stdout],[],[],55)[0]:
            b=os.read(p.stdout.fileno(),4096)
            if not b:break
            log+=b
            print(b.decode(errors='replace'),end='',flush=True)
            if log.endswith(b'# ') and not select.select([p.stdout],[],[],.15)[0]:return log
            if b'Kernel panic' in log or b'SD startup stopped' in log:break
        raise ValueError('no prompt')
    def run(s):
        p.stdin.write(s.encode()+b'\r');p.stdin.flush()
        return prompt()
    boot=prompt()
    assert b'tangUX' in boot
    run('guide; busybox --list; head -3 /proc/meminfo; df -h /')
    assert b'OK-42' in run('touch sample; mkdir sampledir && rmdir sampledir && echo hello > sample && tar -czf a.tgz sample && rm sample && tar -xzf a.tgz && grep -q hello sample && echo OK-$((6*7))')
    assert b'hello' in run('cat samp\t')
    run('date -s @'+str(int(time.time()))+'; ifconfig eth0 10.0.2.15 netmask 255.255.255.0 up; cat /proc/net/dev')
    assert b'verify 8)' in run('fetch https://good.test/ untrusted')
    run('cp testroots /usr/tlnet47/roots')
    assert b'verify 4)' in run('fetch https://wrong.test/ wrong')
    run('date -s @'+str(int(time.time())+3*86400))
    assert b'verify 1)' in run('fetch https://good.test/ expired')
    run('date -s @'+str(int(time.time())))
    assert b'e11360251d1173650cdcd20f111d8f1ca2e412f572e8b36a4dc067121c1799b8' in run('fetch https://good.test/ good && sha256sum good')
    assert b'already exists' in run('fetch https://good.test/ good')
    assert b'abc' in run('fetch https://good.test/chunk chunk && cat chunk')
    run('fetch https://good.test/short short')
    p.stdin.write(b'fetch https://good.test/stall interrupted\r');p.stdin.flush()
    time.sleep(3)
    p.stdin.write(b'\x03');p.stdin.flush()
    assert b'verified good.test' in prompt()
    assert b'timed out while reading HTTP body' in run('fetch https://good.test/stall stalled')
    result=run('ls -a; head -3 /proc/meminfo')
    for name in (b'.part.',b'stalled',b'interrupted',b'short',b'wrong',b'untrusted',b'expired'):
        assert name not in result,name
    print("PASS shell, tab completion, archives, verified RSA fetch, certificate failures, Ctrl-C, short body, stall, existing file")
 finally:
    p.terminate();p.wait()
