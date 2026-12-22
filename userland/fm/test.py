"""Fast terminal smoke test in disposable host directories, no board access."""
import fcntl
import os
from pathlib import Path
import pty
import select
import struct
import subprocess
import tempfile
import termios
import time

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    left,right=root/'left',root/'right'
    left.mkdir()
    right.mkdir()
    payload=bytes(range(256))*40
    (left/'first file').write_bytes(payload)
    (left/'second').write_bytes(b'keep')
    subprocess.run(['cc','-Wall','-Wextra','-Werror',str(Path(__file__).with_name('fm.c')),
                    '-o',str(root/'host')],check=True)
    master,slave=pty.openpty()
    fcntl.ioctl(slave,termios.TIOCSWINSZ,struct.pack('HHHH',32,128,0,0))
    before=termios.tcgetattr(slave)
    proc=subprocess.Popen([root/'host',left,right],stdin=slave,stdout=slave,stderr=slave)
    def send(keys,expect):
        if keys: os.write(master,keys)
        output=b''
        deadline=time.monotonic()+2
        while expect not in output:
            assert time.monotonic()<deadline,(keys,expect,output[-300:])
            if select.select([master],[],[],0.1)[0]:
                output+=os.read(master,8192)
    try:
        send(b'',b'q Quit')
        send(b'cy',b'Copied 10240 bytes')
        assert (right/'first file').read_bytes()==payload
        (right/'first file').write_bytes(b'protected')
        send(b'cy',b'File exists')
        assert (right/'first file').read_bytes()==b'protected'
        send(b'rsecond\r',b'File exists')
        assert (left/'second').read_bytes()==b'keep'
        send(b'\trrenamed\r',b'renamed')
        send(b'dn',b'Cancelled')
        assert (right/'renamed').read_bytes()==b'protected'
        send(b'dy',b'..')
        assert not (right/'renamed').exists()
        send(b'nfolder\r',b'folder')
        send(b'\r',b'/folder')
        send(b'\x7f',b'folder')
        send(b'\x1b[D/sec\r',b'>   second')
        os.write(master,b'q')
        assert proc.wait(timeout=2)==0
        after=termios.tcgetattr(slave)
        # Darwin sets PENDIN internally on noncanonical -> canonical.
        after[3] &= ~getattr(termios,'PENDIN',0)
        before[3] &= ~getattr(termios,'PENDIN',0)
        assert after==before
        print('PASS navigation, copy, no overwrite, rename, delete confirmation, mkdir, find, terminal restore')
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        os.close(master)
        os.close(slave)
