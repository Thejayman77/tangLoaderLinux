"""Pair a new tangUX installation using a physically trusted USB stick."""
import argparse
import asyncio
import hashlib
import ipaddress
import os
from pathlib import Path
import re
import sys

import asyncssh

HERE = Path(__file__).resolve().parent
ROOT = Path.home() / '.local/share/lil-linux/v2'


def address(value):
    ip = ipaddress.IPv4Address(value)
    if ip.is_loopback or ip.is_multicast or ip.is_unspecified or ip.is_reserved:
        raise ValueError('Use the LAN IPv4 address')
    return str(ip)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, data):
    with path.open('xb') as f:
        f.write(data)


def request(home):
    mac, unit = (home/'addresses').read_text().splitlines()
    template = (HERE/'board.sh').read_text()
    for key in ('relay', 'login'):
        public = asyncssh.read_private_key(home/key).export_public_key().decode().strip()
        template = template.replace('@'+key.upper()+'@', public)
    template = template.replace('@MAC@', address(mac))
    tag = sha(address(unit).encode() + template.encode())
    return tag, template.replace('@REQUEST@', tag).encode()


def media(folder):
    if not folder or not folder.is_dir() or folder.is_symlink():
        raise ValueError('Specify the mounted USB directory')
    path = folder/'LILPAIR'
    if path.is_symlink():
        raise ValueError('Unexpected link')
    return path


def prepare(home, args):
    usb = media(args.usb)
    if os.path.lexists(usb):
        raise ValueError('Use a stick without a LILPAIR directory')
    if args.command == 'prepare':
        mac, unit = address(args.mac), address(args.board)
        if mac == unit:
            raise ValueError('Mac and board must differ')
        home.mkdir(parents=True, mode=0o700)
        write(home/'addresses', f'{mac}\n{unit}\n'.encode())
        import relay
        relay.init()
    elif (home/'known_hosts').exists():
        raise ValueError('Already paired')
    _, data = request(home)
    usb.mkdir()
    write(usb/'PAIR.SH', data)
    print('PAIR.SH SHA256', sha(data))


def finish(home, args):
    tag, _ = request(home)
    reply = media(args.usb)/'REPLY.TXT'
    if reply.is_symlink() or not reply.is_file() or reply.stat().st_size > 512:
        raise ValueError('Invalid reply')
    data = reply.read_bytes()
    if sha(data)[:16] != args.code.lower():
        raise ValueError('Reply differs from the code on the board')
    token, client, server = data.decode('ascii').splitlines()
    if token != tag or client == server:
        raise ValueError('Wrong pairing request or duplicate key')
    for key in (client, server):
        if not re.fullmatch(r'ssh-ed25519 [A-Za-z0-9+/]{68}', key) or (
                asyncssh.import_public_key(key).export_public_key().decode().strip() != key):
            raise ValueError('Expected Ed25519 public key')
    pins = {'client.pub': client+'\n', 'known_hosts': '[127.0.0.1]:2226 '+server+'\n'}
    for name, value in pins.items():
        path = home/name
        if path.is_symlink() or (path.exists() and path.read_bytes() != value.encode()):
            raise ValueError('Existing pin differs')
    for name, value in pins.items():
        if not (home/name).exists():
            write(home/name, value.encode())
    print('Paired. SSH config', home/'config')


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='command', required=True)
    for cmd in ('prepare', 'export', 'finish', 'relay', 'share', 'connect'):
        p = sub.add_parser(cmd)
        p.add_argument('name')
        if cmd in ('prepare', 'export', 'finish'):
            p.add_argument('usb', type=Path)
        if cmd == 'prepare':
            p.add_argument('mac')
            p.add_argument('board')
        if cmd == 'finish':
            p.add_argument('code')
    args = parser.parse_args()
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,30}', args.name):
        parser.error('Use a short lowercase name')
    home = ROOT/args.name
    if ROOT.is_symlink() or home.is_symlink():
        parser.error('Unexpected link in private storage')
    os.environ['LIL_PAIR_HOME'] = str(home)
    if args.command in ('prepare', 'export'):
        prepare(home, args)
    elif args.command == 'finish':
        finish(home, args)
    else:
        for name in ('client.pub','known_hosts','login','relay','config','addresses'):
            if not (home/name).is_file() or (home/name).is_symlink():
                parser.error('Incomplete pairing')
        if args.command == 'connect':
            os.execlp('ssh', 'ssh', '-F', str(home/'config'), 'lil')
        if args.command == 'share':
            import host as service
        else:
            import relay as service
        asyncio.run(service.main())


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, asyncssh.Error) as exc:
        sys.exit(str(exc))
