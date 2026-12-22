"""Test the actual transfer handlers over a local pipe with disposable folders."""
import asyncio,os,sys,tempfile,subprocess
from pathlib import Path
src=Path(__file__).resolve().parent
if os.environ.get('PEER')==str(Path(__file__).resolve()):
    from host import serve
    class Reader:
        async def readline(self):return sys.stdin.buffer.readline()
        async def read(self,n):return sys.stdin.buffer.read(n)
    class Writer:
        def write(self,data):
            sys.stdout.buffer.write(data)
            sys.stdout.buffer.flush()
        async def drain(self):pass
    asyncio.run(serve(Reader(),Writer(),Path(os.environ['REMOTE'])))
    sys.exit()
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    remote=root/'mac'
    local=root/'lil-share'
    remote.mkdir()
    local.mkdir()
    subprocess.run(['cc','-DSHARE_TEST','-Wall','-Werror',src/'share.c','-o',root/'share'],check=True)
    (remote/'A file.txt').write_bytes(bytes(range(256))*50)
    (local/'B file.bin').write_bytes(os.urandom(19000))
    (local/'C').write_bytes(b'left')
    (remote/'C').write_bytes(b'right')
    (remote/'external').symlink_to(root/'share')
    (local/'outside').symlink_to(root/'share')
    env=dict(os.environ,HOME=tmp,REMOTE=str(remote),PEER=str(Path(__file__).resolve()),PATH=str(Path(sys.executable).parent)+':'+os.environ['PATH'])
    p=subprocess.run([root/'share'],env=env,input=b'g 1\ny\ns 2\ny\ns 3\ny\ng 3\ny\nq\n',capture_output=True,timeout=5)
    assert p.returncode==0,(p.stderr,p.stdout[-200:])
    for name in ('A file.txt','B file.bin'):assert (remote/name).read_bytes()==(local/name).read_bytes()
    assert (local/'C').read_bytes()==b'left' and (remote/'C').read_bytes()==b'right'
    assert b'external' not in p.stdout and b'outside' not in p.stdout
    print('Both directions, binary data, spaces, no overwrites and symlink exclusion passed')
