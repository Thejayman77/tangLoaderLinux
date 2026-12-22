"""Build the offline, trusted SD catalog. Payloads contain one command each."""
from pathlib import Path
import gzip
import hashlib

src = Path(__file__).resolve().parent
work = src.parents[1]/'.work'

def catalog():
    files = {'pkg': (src/'pkg').read_bytes()}
    rows = []
    def add(name, version, description, data, kind='optional'):
        digest = hashlib.sha256(data).hexdigest()
        rows.append(f'{name} {kind} {version} {digest} {description}\n')
        if kind == 'optional':
            files['repo/'+name+'.gz'] = gzip.compress(data,mtime=0)
    add('cal','1.0','Monthly calendar. Try cal 2 2028',(src/'cal').read_bytes())
    for name,desc in [('guess','Guess a number from 1 to 100'),('mandel','Draw the Mandelbrot set')]:
        lua = (src.parent/'lua'/(name+'.lua')).read_bytes()
        add(name,'1.0',desc,b'#!/usr/tl59/lua\nlocal run = (function()\n'+lua+b'\nend)()\nrun()\n')
    add('vidtest','1.0','Display comparison under load. Run on the Tang console',
        (work/'pkg/vidtest').read_bytes())
    add('life','1.0',"Conway's Game of Life. Try life 100",(src/'life').read_bytes())
    add('sysinfo','1.0','Uptime, RAM, load and mounted storage',(src/'sysinfo').read_bytes())
    add('web','1.2','Text web browser. Try web example.com',(work/'web/web').read_bytes())
    for name,version,desc,path in [('fm','1.1','Tang Files','fm/fm'),
            ('lua','5.5.1','Lua interpreter','lua/lua'),
            ('ssh','2026.95','Dropbear SSH','ssh/dropbearmulti'),
            ('scp','2026.95','Secure copy','ssh/scp')]:
        add(name,version,desc,(work/path).read_bytes(),'base')
    for name,desc in [('spark','Turn on all 25 lights'),('edit','Code Desk with Nano and Lua'),
                      ('pulse','Live CPU, RAM and network monitor'),('irc','IRC with TLS, plain guest mode and server favorites')]:
        folder=src.parent/'apps82' if name in ('spark','edit') else work/'apps82'
        add(name,'1.3' if name=='irc' else '1.0',desc,(folder/name).read_bytes())
    files['center']=(work/'apps86/center').read_bytes()
    add('center','1.0','Application Center. Manage packages on SD',files['center'],'base')
    add('bbs','1.1','ANSI bulletin boards with phonebook and favorites. Plain Telnet',(work/'apps86/bbs').read_bytes())
    add('news','1.0','Usenet reader. Browse text groups and threads over TLS',(work/'news88/news').read_bytes())
    for name,desc in [('desk',"lil'Desk. Keyboard desktop and app menus"),
                      ('share','Network Files. Exchange files with a paired computer over SSH'),
                      ('vault','Lantern Vault. Recover three relics before the lamp goes dark'),
                      ('haul','Starhaul. Trade cargo across four ports in twelve jumps')]:
        folder=src.parent/'desk89' if name in ('vault','haul') else work/'desk89'
        add(name,'1.1' if name=='share' else '1.0',desc,(folder/name).read_bytes())
    files['repo/index'] = ''.join(rows).encode()
    return files
