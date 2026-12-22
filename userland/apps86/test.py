"""Local keyboard, package and Telnet smoke checks. No public connections."""
from pathlib import Path
import os,pty,socket,select,subprocess,tempfile,termios,sys
src=Path(__file__).resolve().parent
sys.path.insert(0,str(src.parent/'pkg'))
from catalog import catalog

with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    for name,data in catalog().items():
        p=root/'lil'/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(data)
    (root/'lil/installed').mkdir()
    pkg=(root/'lil/pkg').read_text().replace('#!/usr/tl59/sh','#!/bin/sh').replace('bin=/usr/tl59','bin='+d)
    pkg=pkg.replace('command -v "$name"','false').replace('ln -sT ','ln -s ').replace('ln -T ','ln ').replace('            sync','            :')
    (root/'pkg').write_text(pkg)
    (root/'pkg').chmod(0o700)
    for name in ['center','bbs']:
        subprocess.run(['cc','-Wall','-Werror','-DBIN="'+d+'/"',src/(name+'.c'),'-o',root/name],check=True)
    s=subprocess.run([root/'center'],input=b'ivuyrnr yryq',capture_output=True,timeout=5,check=True).stdout
    for word in [b'Installed cal',b'SHA-256 OK',b'is current',b'Removed cal']:
        assert word in s,word
    assert not (root/'cal').is_symlink()
    print('Center install, verify, update check, cancel and remove passed')
    def phone(keys):
        out=subprocess.run([root/'bbs'],input=keys+b'q\n',capture_output=True,timeout=4,check=True,
            env=dict(os.environ, HOME=d)).stdout
        return out.split(b'\033[2J')[-1]
    assert b'15 found' in phone(b'')
    assert b'Time Traveler' in phone(b'g\n') and b'ISCA BBS' not in phone(b'g\n')
    assert b'1 found' in phone(b'/amiga\n')
    assert b'Favorite saved.' in phone(b'+ 3\n')
    assert b'Already a favorite' in phone(b'+ BBS.ISCABBS.COM:23\n')
    assert b'Favorite saved.' in phone(b'+ example.org:2323 My Board\n')
    favorites=phone(b'f\n')
    assert b'ISCA BBS' in favorites and b'My Board' in favorites and b'2 found' in favorites
    assert b'My Board' in phone(b'n\n')
    assert b'Invalid address' in phone(b'host:65536\n')
    assert b'0 found' in phone(b'- 3\n- 16\nf\n')
    assert b'ISCA BBS' in phone(b's\n')
    print('Phonebook categories, search, duplicate prevention, save, reload, paging and removal passed')
    m,t=pty.openpty()
    orig=termios.tcgetattr(t)
    listener=socket.socket()
    listener.bind(('127.0.0.1',0))
    listener.listen()
    listener.settimeout(3)
    child=subprocess.Popen([root/'bbs'],stdin=t,stdout=t,stderr=t,env=dict(os.environ,HOME=d))
    data=b''
    def wait(pat):
        global data
        while pat not in data:
            assert select.select([m],[],[],3)[0],(pat,data[-100:])
            data+=os.read(m,8192)
        data=data.split(pat,1)[1]
    try:
        wait(b'Dial > ')
        os.write(m,b'127.0.0.1:%d\n'%listener.getsockname()[1])
        conn,_=listener.accept()
        conn.settimeout(3)
        wait(b'Ctrl+]')
        conn.sendall(b'\xff\xfd\x1f\xff\xfd\x18\xff\xfa\x18\x01\xff\xf0\x1b[2J\x1b[4;6H\x1b[1;32mHello\x1b[6n')
        wait(b'\x1b[92;40mHello')
        wait(b'\x1b[7;35H')
        os.write(m,b'a')
        response=b''
        while not response.endswith(b'a'):
            chunk=conn.recv(256)
            assert chunk
            response+=chunk
        assert b'\x00P\x00\x19' in response and b'ANSI' in response and b'\x1b[4;11R' in response,response
        os.write(m,b'\x1d')
        wait(b'Disconnected.')
        os.write(m,b'q\n')
        assert child.wait(3)==0 and orig==termios.tcgetattr(t)
        print('BBS loopback negotiation, dimensions, color, cursor, keys, hangup and terminal restore passed')
    finally:
        if child.poll() is None:child.kill()
