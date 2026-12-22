"""DER trust store. Index issuer candidates by encoded name, never by trust."""
from pathlib import Path
import re,base64,struct,sys,hashlib
def field(b,i):
    tag=b[i]; n=b[i+1]; j=i+2
    if n>127:
        size=n-128
        assert 0<size<=4
        n=int.from_bytes(b[j:j+size],'big');j+=size
    assert j+n<=len(b)
    return tag,j,j+n
def subject(b):
    _,p,end=field(b,0)
    assert end==len(b)
    _,p,_=field(b,p)
    if b[p]==160:p=field(b,p)[2]
    for _ in range(4):p=field(b,p)[2]
    tag,_,end=field(b,p)
    assert tag==48
    return b[p:end]
def key(name):
    h=2166136261
    for c in name:h=((h^c)*16777619)&0xffffffff
    return h
source=Path(sys.argv[1]).read_bytes()
certs=[base64.b64decode(body) for body in re.findall(rb'-----BEGIN CERTIFICATE-----(.*?)-----END CERTIFICATE-----',source,re.S)]
assert 0<len(certs)<512
data=b''; table=b''
for cert in certs:
    assert len(cert)<8192
    table+=struct.pack('<III',key(subject(cert)),4+len(certs)*12+len(data),len(cert))
    data+=cert
out=struct.pack('<I',len(certs))+table+data
Path(sys.argv[2]).write_bytes(out)
print(len(certs),len(out),hashlib.sha256(out).hexdigest())
