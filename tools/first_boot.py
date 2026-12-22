"""Temporary CP6 boot proof. Preserve the reference kernel layout and getty."""
from pathlib import Path
from bundle import bundle
import hashlib

image = Path('../Image').read_bytes()
original = b'#! /bin/sh\n\nmount -t devtmpfs devtmpfs /dev\nmkdir -p /dev/pts /dev/shm\nmount -a\n'
script = b'#!/bin/sh\nmount -t devtmpfs devtmpfs /dev\nmount -a\nuname -srm >/dev/console\n'
assert len(script) <= len(original) and image.count(original)==1
offset = image.index(original)
assert b'etc/init.d/rcS\0' in image[offset-18:offset]
image=image.replace(original,script.ljust(len(original),b' '))
out=bundle(image,Path('probe.dtb').read_bytes(),Path('../opensbi.bin.tangnano20k').read_bytes())
Path('linux.tlx').write_bytes(out)
print(len(out),hashlib.sha256(out).hexdigest())
