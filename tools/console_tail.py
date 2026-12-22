"""Read a stable CP6 trace-build console history via controller HTTP."""
import re, sys, time
from sweep import peek, web


def capture(request):
    def count():
        msg=request('GET','/api/shell')['msg']
        m=re.search(r'core id 0x0A, core status 0x0001, info 0x4C58([0-9A-F]{4})',msg)
        if not m:
            raise RuntimeError(msg)
        return int(m[1],16)
    for _ in range(8):
        n=count()
        a=peek(request,0xc00,64)+peek(request,0xc40,64)
        if n==count():
            return n,bytes(a[i%128] for i in range(max(0,n-128),n))
        time.sleep(.2)
    raise RuntimeError('UART still moving')


if __name__=='__main__':
    n,data=capture(web(sys.argv[1]))
    print(time.strftime('%Y-%m-%d %H:%M:%S %z'),n,repr(data))
