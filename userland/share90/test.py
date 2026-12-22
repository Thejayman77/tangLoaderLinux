"""Reproduce Dropbear's stderr mode change with all console descriptors on one tty."""
import os,sys,pty,select,subprocess,tempfile,fcntl
from pathlib import Path
src=Path(__file__).resolve()
if os.environ.get('PEER')==str(src):
    os.set_blocking(2,False)
    for cmd in sys.stdin:
        assert cmd=='LIST\n'
        print('LIST 0',flush=True)
    sys.exit()
with tempfile.TemporaryDirectory() as tmp:
    exe=Path(tmp)/'share'
    subprocess.run(['cc','-Wall','-Werror','-DSHARE_TEST',src.parents[1]/'desk89/share.c','-o',exe],check=True)
    m,t=pty.openpty()
    p=subprocess.Popen([exe],stdin=t,stdout=t,stderr=t,env=dict(os.environ,HOME=tmp,PEER=str(src)))
    def wait(pat):
        data=b''
        while pat not in data:
            assert select.select([m],[],[],3)[0],(p.poll(),data[-140:])
            data+=os.read(m,8192)
    try:
        wait(b'share > ')
        assert os.get_blocking(t),'SSH stderr changed the console input flags'
        assert p.poll() is None
        os.write(m,b'r\n')
        wait(b'share > ')
        os.write(m,b'q\n')
        assert p.wait(2)==0
        print('Shared console remained blocking. Prompt, refresh and quit passed.')
    finally:
        if p.poll() is None:p.kill()
        p.wait()
        os.close(m);os.close(t)
