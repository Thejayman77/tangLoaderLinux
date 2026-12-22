from pathlib import Path
import os,pty,termios,subprocess,tempfile,select
src=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    subprocess.run(['cc','-Wall','-Werror',f'-DBIN="{tmp}/"',src/'desk.c','-o',root/'desk'],check=True)
    (root/'irc').write_text('#!/bin/sh\necho "Mock chat ready"\nread answer\n')
    (root/'irc').chmod(0o700)
    m,t=pty.openpty()
    before=termios.tcgetattr(t)
    p=subprocess.Popen([root/'desk'],stdin=t,stdout=t,stderr=t)
    buf=b''
    def wait(word):
        global buf
        while word not in buf:
            assert select.select([m],[],[],2)[0],(word,buf[-120:])
            buf+=os.read(m,8192)
        buf=buf.split(word,1)[1]
    try:
        for title,key in [(b'Tang Files',b'\x1b[C'),(b'Web Browser',b'\x1b[B'),(b'IRC Chat',b'\n'),(b'Mock chat ready',b'q\n'),(b'IRC Chat',b'3'),(b'Lua Lab',b'4'),(b'Lantern Vault',b'5'),(b'System Monitor',b'q')]:
            wait(title)
            os.write(m,key)
        wait(b'\x1b[?25h')
        assert p.wait(2)==0
        after=termios.tcgetattr(t)
        # BSD may set PENDIN when toggling canonical input.
        after[3]&=~getattr(termios,'PENDIN',0)
        assert after==before
        print('All menus, arrows, app launch, return and terminal restore passed')
    finally:
        if p.poll() is None:p.kill()
