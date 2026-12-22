"""Run a pre-load diagnostic on one explicitly selected tangLoader host."""
import argparse
from datetime import datetime
import sys
import csv
from http.client import HTTPConnection
import json
import struct
import time


def web(host):
    def request(method, path):
        link = HTTPConnection(host, timeout=5)
        try:
            link.request(method, path, headers={'X-TangLoader': '1'})
            response = link.getresponse()
            body = json.loads(response.read())
            if response.status != 200 or body.get('ok') is not True:
                raise RuntimeError(body)
            return body
        finally:
            link.close()
    return request


def peek(request, addr, size):
    result = request('GET', f'/api/creg?addr={addr:#x}&n={size}')
    data = bytes.fromhex(result['data'])
    if result['addr'] != addr or len(data) != size:
        raise ValueError(result)
    return data


def poke(request, addr, value):
    # Linux-only atomic shell extension. Separate CREG_ADDR and CREG_WR
    # requests could interleave with an S3 input poll. Verify by readback.
    if addr not in (0xc80, 0xc81) or not 0 <= value <= 255:
        raise ValueError(addr)
    word = (0x25 << 24) | (0x4c58 << 9) | ((addr & 1) << 8) | value
    result = request('POST', f'/api/jtag?ir=0x42&bits=32&n=1&dr={word:08X}')
    if len(result['in']) != 1:
        raise RuntimeError(result)


def notice(message):
    print(datetime.now().astimezone().isoformat(timespec='milliseconds'), message,
          file=sys.stderr, flush=True)


def measure(request, tap, mode, announce=notice):
    if not (0 <= tap <= 127 and 0 <= mode <= 7) or (mode & 4 and tap):
        raise ValueError('invalid delay')
    if 'core id 0x0A, core status 0x' not in request('GET','/api/shell')['msg']:
        raise RuntimeError('Linux core required')
    def status():
        return peek(request, 0xc80, 6)
    initial = status()
    if initial[5] != 0xd6 or initial[2] not in (0,4):
        raise RuntimeError('diagnostic absent, busy or locked')
    poke(request, 0xc80, tap)
    if status() != bytes([tap])+initial[1:]:
        raise RuntimeError('tap write failed')
    if (initial[1] ^ mode) & 1:
        state = 'OFF (DVI)' if mode & 1 else 'ON'
        announce(f'HDMI data islands switching {state}. A brief panel resync is expected.')
        if status() != bytes([tap])+initial[1:]:
            raise RuntimeError('state changed before switch')
    poke(request, 0xc81, 0xa0 | mode)
    deadline = time.monotonic()+5
    while True:
        meta = status()
        if meta == bytes([tap, mode, 4, tap, (initial[4]+1)&255, 0xd6]):
            break
        if meta[2] not in (1,3) or time.monotonic() > deadline:
            raise RuntimeError(f'unexpected sweep status {meta.hex()}')
        time.sleep(.05)
    def counters():
        return peek(request, 0xc00, 64)+peek(request, 0xc40, 64)
    raw = counters()
    if raw != counters() or meta != status():
        raise RuntimeError('unstable results')
    errors = struct.unpack('<32I', raw)
    if max(errors) > 98304:
        raise RuntimeError('invalid count')
    return errors


def run(request, output, phase, announce=notice):
    notice(f'{phase} phase. Watch for signal loss between switches.')
    writer = csv.writer(output)
    writer.writerow(['phase','sample','islands','delay','tap']+[f'DQ{i}' for i in range(32)])
    for mode in (2,3,0,1):
        for tap in [-1,*range(128)]:
            counts = measure(request, max(0,tap), mode | (4 if tap<0 else 0), announce)
            writer.writerow([phase,'early' if mode&2 else 'falling',int(not mode&1),
                             'static' if tap<0 else 'dynamic',max(0,tap),*counts])
            output.flush()
    # Restore the normal static falling/HDMI configuration.
    restored = measure(request,0,4,announce)
    notice(f'{phase} complete. Static falling HDMI restored. Final per-bit errors {restored}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('host',help='controller hostname or IP address')
    parser.add_argument('phase', choices=['cold','warm'])
    parser.add_argument('output')
    parser.add_argument('--watch',action='store_true',help='pause for operator announcement before switches')
    args = parser.parse_args()
    def announce(message):
        if args.watch:
            notice(message)
            input('Press Enter after announcing to the observer. ')
        notice(message)
    with open(args.output,'x') as out:
        run(web(args.host), out, args.phase, announce)
