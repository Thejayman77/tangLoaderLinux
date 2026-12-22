"""Short host PTY smoke check. Does not emulate the board's display."""
import os
from pathlib import Path
import pty
import select
import subprocess
import termios
import time

root=Path(__file__).resolve().parents[2]
exe=root/'.work/pkg/host'
exe.parent.mkdir(parents=True,exist_ok=True)
source=root/'userland/pkg/vidtest.c'
subprocess.run(['cc','-Wall','-Wextra','-Werror','-Os',source,'-o',exe],check=True)
master,slave=pty.openpty()
saved=termios.tcgetattr(slave)
proc=subprocess.Popen([exe,source],stdin=slave,stdout=slave,stderr=slave)
def wait_for(label):
    data=b''
    end=time.monotonic()+2
    while label not in data:
        assert time.monotonic()<end and select.select([master],[],[],2)[0],label
        data=data[-16384:]+os.read(master,8192)
try:
    wait_for(b'IDLE')
    for key,label in [(b'2',b'RAM COPY'),(b'3',b'REDRAW'),(b'5',b'2ND FILE'),
                      (b'6',b'MOTION'),(b'a',b'IDLE'),(b'q',b'Work completed')]:
        os.write(master,key)
        wait_for(label)
    assert proc.wait(timeout=2)==0
    restored=termios.tcgetattr(slave)
    # Darwin sets a transient pending-input flag on returning to canonical mode.
    for t in (saved,restored):
        t[3] &= ~getattr(termios,'PENDIN',0)
    assert saved==restored
    print('Mode selection, exit and terminal restoration passed')
finally:
    if proc.poll() is None:
        proc.kill()
        proc.wait()
    os.close(master)
    os.close(slave)
