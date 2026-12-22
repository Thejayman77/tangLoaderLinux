"""Build a Unit 1 archive with public pins only and serve it to that board."""
import hashlib, io, sys, tarfile
from http.server import BaseHTTPRequestHandler,HTTPServer
from relay import init,home,mac,unit,public,asyncssh,Path

src=Path(__file__).resolve().parent
work=src.parents[1]/'.work'
sys.path.insert(0,str(src.parent/'pkg'))
from catalog import catalog
init()
def pin(name):
    return public(asyncssh.read_private_key(home/name))

files={'scp':work/'ssh/scp','fm':work/'fm/fm','lua':work/'lua/lua','dropbearmulti':work/'ssh/dropbearmulti',
       'LICENSE.lua':work/'lua/LICENSE.lua','LICENSE.dropbear':work/'ssh/LICENSE.dropbear',
       'LICENSE.musl':work/'userland/src/musl-1.2.5/COPYRIGHT',
       'ssh-start':src/'ssh-start','lab':src/'lab','guide.extra':(src/'guide').read_bytes()+(src.parent/'pkg/guide').read_bytes(),
       'pair/mac':mac+'\n','pair/.ssh/known_hosts':mac+' '+pin('relay')+'\n',
       'pair/login.pub':pin('login')+'\n'}
for name in ('hello','mandel','guess','start'):
    files[f'examples/{name}.lua']=src.parent/f'lua/{name}.lua'
files.update(catalog())
out=io.BytesIO()
with tarfile.open(fileobj=out,mode='w:gz',format=tarfile.USTAR_FORMAT) as tar:
    for name,path in files.items():
        data=path.read_bytes() if isinstance(path,Path) else path.encode() if isinstance(path,str) else path
        entry=tarfile.TarInfo(name)
        entry.mode=0o700 if name in ('center','pkg','scp','fm','lua','dropbearmulti','ssh-start','lab') else 0o600
        entry.size=len(data)
        tar.addfile(entry,io.BytesIO(data))
payload=out.getvalue()
digest=hashlib.sha256(payload).hexdigest()
class Package(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.client_address[0]!=unit or self.path!='/apps.tgz':
            return self.send_error(403)
        self.send_response(200)
        self.send_header('Content-Length',str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
        self.server.sent=True
with HTTPServer((mac,8051),Package) as http:
    print(f'http://{mac}:8051/apps.tgz {digest}',flush=True)
    http.sent=False
    while not http.sent:
        http.handle_request()
