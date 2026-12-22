"""Paired drop folder for Network Files. No shell, forwarding, overwrite or directory traversal."""
import asyncio,os,stat,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'apps'))
from relay import home,mac,unit,asyncssh

root=Path.home()/'lil-share'
limit=16*1024*1024
def valid(name):
    return 0<len(name)<=90 and not name.startswith('.') and '/' not in name and all(32<=ord(c)<127 for c in name)

async def serve(reader,writer,folder):
    while True:
        line=await reader.readline()
        if not line or len(line)>128 or not line.endswith(b'\n'):return
        cmd=line[:-1].decode('ascii')
        if cmd=='LIST':
            entries=[]
            with os.scandir(folder) as it:
                for e in it:
                    if not valid(e.name) or not e.is_file(follow_symlinks=False):continue
                    st=e.stat(follow_symlinks=False)
                    if st.st_nlink==1 and st.st_size<=limit:entries.append((e.name,st.st_size))
                    if len(entries)>=256:break
            writer.write(f'LIST {len(entries)}\n'.encode())
            for name,size in sorted(entries):
                writer.write(f'{size} {name}\n'.encode())
        elif cmd.startswith('GET ') and valid(cmd[4:]):
            try:
                fd=os.open(folder/cmd[4:],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            except OSError:
                writer.write(b'ERR\n')
                continue
            with os.fdopen(fd,'rb') as f:
                st=os.fstat(fd)
                if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_size>limit:
                    writer.write(b'ERR\n')
                    continue
                left=st.st_size
                writer.write(f'DATA {left}\n'.encode())
                while left:
                    data=f.read(min(left,16384))
                    if not data:return
                    writer.write(data)
                    await writer.drain()
                    left-=len(data)
        elif cmd.startswith('PUT '):
            _,size,name=cmd.split(' ',2)
            if not size.isdigit() or int(size)>limit or not valid(name):return
            if os.path.lexists(folder/name):
                writer.write(b'EXISTS\n')
                continue
            with tempfile.NamedTemporaryFile(dir=folder,prefix='.incoming-') as f:
                writer.write(b'READY\n')
                left=int(size)
                while left:
                    chunk=await reader.read(min(left,16384))
                    if not chunk:return
                    f.write(chunk)
                    left-=len(chunk)
                f.flush()
                os.fsync(f.fileno())
                try:os.link(f.name,folder/name)
                except FileExistsError:writer.write(b'EXISTS\n')
                else:writer.write(b'OK\n')
        else:return
        await writer.drain()

class Peer(asyncssh.SSHServer):
    def connection_made(self,conn):
        if conn.get_extra_info('peername')[0]!=unit:conn.abort()
    def public_key_auth_supported(self):return True
    def validate_public_key(self,username,key):
        return username=='lil' and key==client

async def handle(proc):
    try:
        if proc.command=='share-v1':
            await asyncio.wait_for(serve(proc.stdin,proc.stdout,root),3600)
            proc.exit(0)
            return
    except (OSError,ValueError,asyncssh.Error):pass
    proc.exit(1)

async def main():
    global client
    os.umask(0o077)
    root.mkdir(mode=0o700,exist_ok=True)
    if root.is_symlink() or not root.is_dir():raise SystemExit('Expected a private lil-share directory')
    client=asyncssh.read_public_key(home/'client.pub')
    async with await asyncssh.listen(mac,2231,server_factory=Peer,
            server_host_keys=[str(home/'relay')],process_factory=handle,
            encoding=None,allow_pty=False,agent_forwarding=False,x11_forwarding=False) as server:
        print(f'Sharing {root} with paired Unit 1. Ctrl+C stops sharing.',flush=True)
        await server.wait_closed()
if __name__=='__main__':
    try:asyncio.run(main())
    except KeyboardInterrupt:pass
