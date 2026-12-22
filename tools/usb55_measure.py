"""Unit 1, with F11 enabled and the read-only stick already scanned.
Run once per mode on distinct 256-sector ranges to reject cache hits.
"""
import argparse
import http.client
import json
import re
import time

from console49_client import Console


class Bench(Console):
    quiet = False

    def exchange(self, send=b""):
        reply = super().exchange(send)
        if self.quiet and send.endswith(b"\r"):
            time.sleep(15)
        return reply

    def checked(self, line):
        out, code = self.run(line, 90)
        print(out.decode(errors='replace'), flush=True)
        if code:
            raise RuntimeError(f"guest exit {code}")
        return out

    def counters(self):
        for _ in range(4):
            self.http.request('GET', '/api/tlro')
            response = self.http.getresponse()
            data = json.loads(response.read())
            if response.status == 200 and 'perf' in data:
                return data['usb'] + data['perf']
            time.sleep(.2)
        raise RuntimeError("USB counters unavailable")


def measure(mode, offset):
    if offset < 0 or offset % 256 or offset + 256 > 60948480:
        raise ValueError("Use a fresh aligned sector range on the test stick")
    c = Bench()
    before = c.counters()
    if mode >= 2 and before[7]:
        raise RuntimeError("Shell write mismatches recorded")
    base = "/sys/class/net/tl0/drive"
    check = f"test $(cat /sys/block/tlusb/ro) = 1 && test $(cat /sys/block/tlusb/size) = 60948480"
    status = c.checked(f"{check} && echo mode {mode} > {base} && cat {base}_stats")
    expected = f"mode={mode} crc=0".encode()
    if expected not in status:
        raise RuntimeError("Check mode and CRC count")
    c.quiet = True
    out = c.checked(f"cat /proc/uptime; dd if=/dev/tlusb of=/dev/null bs=512 skip={offset} count=256 && cat /proc/uptime")
    c.quiet = False
    after = c.counters()
    print(before, after)
    if expected not in c.checked(f"cat {base}_stats"):
        raise RuntimeError("Unexpected mode or CRC failure")
    start, end = map(float, re.findall(rb'(?m)^([0-9]+\.[0-9]+) ', out))
    n, bot, pub, gap, scans, naks, deferred, bad, fixed, cmds, txscans, txbytes, skips = [
        (y-x) % 2**32 for x,y in zip(before, after, strict=True)]
    if n != 256 or b'256+0 records out' not in out or bad or not cmds:
        raise RuntimeError("Incomplete, cached or unreliable sample")
    if skips != (n+cmds if mode >= 2 else 0):
        raise RuntimeError("Unexpected staging path")
    ms = (end-start)*1000/n
    print(f"mode {mode}  {end-start:.2f}s  {128/(end-start):.2f} KiB/s  {ms:.2f} ms/sector")
    print(f"BOT {bot/1000/n:.2f}  publish {pub/1000/n:.2f}  other {ms-(bot+pub)/1000/n:.2f}")
    print(f"{cmds} commands, {scans/n:.2f} scans/sector, {naks} NAKs, {deferred} deferred")
    print(f"wrapper {txscans/cmds:.2f} scans, {txbytes/cmds:.2f} bytes per command, {skips} skipped checks")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', type=int, choices=range(4))
    parser.add_argument('offset', type=int)
    args = parser.parse_args()
    measure(args.mode, args.offset)
