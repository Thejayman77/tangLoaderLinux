"""Pin board public keys from the authenticated stage.sh output."""
import sys
from relay import home,asyncssh

lines=sys.stdin.read().splitlines()
if not lines or lines[-1]!='READY':
    sys.exit('Incomplete staging log')
for label,filename,prefix in [('client','client.pub',''),('host','known_hosts','[127.0.0.1]:2226 ')]:
    key=asyncssh.import_public_key(lines[lines.index(label)+1])
    if key.get_algorithm()!='ssh-ed25519':
        sys.exit('Unexpected key type')
    path=home/filename
    pin=prefix+key.export_public_key().decode().strip()+'\n'
    if path.exists() and path.read_text()!=pin:
        sys.exit('Existing pin differs: '+filename)
    path.write_text(pin)
