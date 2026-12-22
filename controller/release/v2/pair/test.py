"""Run the kit with isolated homes, stand-in key generation and local SSH."""
import asyncio
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

import asyncssh


async def network(home, board):
    os.environ['LIL_PAIR_HOME'] = str(home)
    import host
    import relay
    assert host.root == home/'files'
    assert relay.unit == '192.168.1.12' and relay.mac == '192.168.1.10'
    host.unit = relay.unit = '127.0.0.1'
    client = asyncssh.read_private_key(board/'client')
    host.client = relay.client = asyncssh.read_public_key(home/'client.pub')
    assert client.convert_to_public() == host.client
    bridge = relay.Bridge()
    assert bridge.validate_public_key('lil',host.client)
    assert not bridge.validate_public_key('root',host.client)
    assert not bridge.server_requested('0.0.0.0',2226)
    assert not bridge.server_requested('127.0.0.1',2227)
    assert bridge.server_requested('127.0.0.1',2226)
    host.root.mkdir()
    trusted = asyncssh.import_public_key((board/'.ssh/known_hosts').read_text().split(' ',1)[1])
    options = dict(username='lil', known_hosts=([trusted],[],[]), agent_path=None, config=None)
    async with await asyncssh.listen('127.0.0.1',0,server_factory=host.Peer,
            server_host_keys=[str(home/'relay')],process_factory=host.handle,
            encoding=None,allow_pty=False,agent_forwarding=False,x11_forwarding=False) as server:
        port = server.get_port()
        try:
            async with asyncssh.connect('127.0.0.1',port,client_keys=[str(home/'login')],**options):
                raise AssertionError('wrong key allowed')
        except asyncssh.PermissionDenied:
            pass
        async with asyncssh.connect('127.0.0.1',port,client_keys=[client],**options) as conn:
            async with conn.create_process('share-v1',encoding=None) as proc:
                proc.stdin.write(b'PUT 4 test.bin\n')
                assert await proc.stdout.readline() == b'READY\n'
                proc.stdin.write(b'\x00ab\xff')
                assert await proc.stdout.readline() == b'OK\n'
                proc.stdin.write(b'GET test.bin\n')
                assert await proc.stdout.readline() == b'DATA 4\n'
                assert await proc.stdout.readexactly(4) == b'\x00ab\xff'
                proc.stdin.write_eof()
    print('PASS relay policy, SSH wrong key denied, loopback Network Files PUT and GET')


def check(tmp):
    kit, base, stick = tmp/'kit', tmp/'lil', tmp/'usb'
    base.mkdir()
    stick.mkdir()
    archive = Path(__file__).resolve().parents[4]/'.work/release99/linux-v2-pair-internal.zip'
    with zipfile.ZipFile(archive) as z:
        assert set(z.namelist()) == {'pair.py','board.sh','host.py','relay.py','README.txt'}
        z.extractall(kit)
    sys.path.insert(0,str(kit))
    env = dict(os.environ,HOME=str(tmp),PYTHONNOUSERSITE='1')
    def run(cmd, fail=False, reply=''):
        p = subprocess.run(cmd,env=env,cwd=kit,capture_output=True,text=True,input=reply,timeout=8)
        assert (p.returncode!=0) == fail,(p.stdout,p.stderr)
        return p.stdout
    def mac(cmd, *args, name='den', fail=False):
        return run([sys.executable,'-B','pair.py',cmd,name,stick,*args],fail)
    media = stick/'LILPAIR'
    pair = base/'pair'
    # Mimic Dropbear's public line with disposable OpenSSH keys.
    keygen=tmp/'dropbearkey'
    keygen.write_text("""#!/bin/sh
set -eu
ssh-keygen -q -N '' "$@"
cat "$4.pub"
""")
    keygen.chmod(0o700)
    def board(fail=False, reply='PAIR'):
        source = (media/'PAIR.SH').read_text()
        source = source.replace('/mnt/usb',str(stick)).replace('/usr/tl59/lil',str(base))
        source = source.replace('PATH=/usr/tl59:',f'PATH={tmp}:').replace('\nsync\n','\n:\n').replace('    sync\n','    :\n')
        script = tmp/'board.sh'
        script.write_text(source)
        return run(['/bin/sh',script],fail,reply+'\n')
    args = ('192.168.1.10','192.168.1.12')
    mac('prepare',*args,name='../bad',fail=True)
    mac('prepare',*args)
    board(True,'no')
    assert not pair.exists()
    output = board()
    response = (media/'REPLY.TXT').read_bytes()
    code = hashlib.sha256(response).hexdigest()[:16]
    assert code in output
    assert all(b'PRIVATE KEY' not in p.read_bytes() for p in media.iterdir())
    home = tmp/'.local/share/lil-linux/v2/den'
    mac('finish','0000000000000000',fail=True)
    assert not (home/'client.pub').exists()
    shutil.rmtree(media)
    mac('prepare',*args,fail=True)
    mac('prepare',*args,name='other')
    board(True)
    (media/'REPLY.TXT').write_bytes(response)
    mac('finish',code,name='other',fail=True)
    shutil.rmtree(media)
    mac('export')
    board()
    assert response == (media/'REPLY.TXT').read_bytes()
    mac('finish',code)
    mac('finish',code)
    assert (home/'known_hosts').read_text() == '[127.0.0.1]:2226 '+(pair/'host.pub').read_text()
    assert (pair/'login.pub').read_bytes()==asyncssh.read_private_key(home/'login').export_public_key()
    assert (pair.stat().st_mode & 0o777)==0o700
    assert all((home/n).stat().st_mode & 0o077 == 0 for n in ('login','relay'))
    print('PASS approval, pins, wrong device and code refused, retry, isolated private keys')
    asyncio.run(asyncio.wait_for(network(home,pair),8))


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as work:
        check(Path(work))
