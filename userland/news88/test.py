from pathlib import Path
import os,subprocess,tempfile,re
with tempfile.TemporaryDirectory() as folder:
    exe=Path(folder)/'check'
    subprocess.run(['cc','-Wall','-Wextra','-Werror','-DNEWS_HOST',Path(__file__).with_name('news.c'),'-o',exe],check=True)
    def run(script, replies):
        # Host-only transport uses descriptor 3 for both directions.
        import socket
        left,right=socket.socketpair()
        left.sendall(replies)
        left.shutdown(socket.SHUT_WR)
        proc=subprocess.run(['sh','-c',f'exec 3<&{right.fileno()}; exec "$1"','check',exe],pass_fds=[right.fileno()],input=script,capture_output=True,env=dict(os.environ,HOME=folder),timeout=4,check=True)
        right.close()
        commands=left.recv(1024)
        left.close()
        out=re.sub(rb'\x1b\[[0-9;]*[mHJ]',b'',proc.stdout)
        assert max(map(len,out.splitlines()))<128
        return out,commands
    headers=(b'211 20 1 20 comp.sys.cbm\r\n224 Overview\r\n'
             b'19\tHello\tAlice <a@test>\tDec 1\t<one>\t\t12\t2\r\n'
             b'20\tRe: Hello\tBob\tDec 2\t<two>\t<one>\t12\t2\r\n.\r\n')
    article=b'220 OK\r\nContent-Transfer-Encoding: quoted-printable\r\n\r\nHey=20=\r\nthere\r\n..dot\r\n=1B[2J\r\n.\r\n'
    out,cmd=run(b'1\n*\n2\nb\n\np\nb\nf\nq\n',b'201 hello\r\n'+headers+article+b'423 empty\r\n'+headers[headers.index(b'224'):])
    assert b'> Re: Hello' in out and b'Hey there' in out and b'.dot' in out and b'?[2J' in out
    assert cmd==b'GROUP comp.sys.cbm\r\nOVER 3-20\r\nARTICLE 20\r\nOVER 1-2\r\nOVER 3-20\r\n',cmd
    out,cmd=run(b'f\n1\nr\nh\n/amiga\nq\n',b'200 hello\r\n'+headers+article+b'215 groups\r\ncomp.sys.amiga.misc 20 2 y\r\n.\r\n')
    assert b'#20' in out and b'1 unmarked' in out and b'Group search' in out
    assert cmd.endswith(b'ARTICLE 20\r\nLIST ACTIVE *amiga*\r\n')
    print('Threads, body, escaping, pages, marks, resume, favorites and group search passed')
