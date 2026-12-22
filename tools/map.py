"""Adapt Sipeed's reference DTB for the area probe, never in place."""
import csv, sys
import subprocess as sp
from pathlib import Path

csr = Path(sys.argv[1]) if len(sys.argv)>1 else Path('fit4/csr.csv')
reference = csr.parent.parent / 'sipeed_tang_nano_20k.dtb'
rows = list(csv.reader(csr.read_text().splitlines()))
def address(kind, key):
    row, = [row for row in rows if row[:2] == [kind, key]]
    return int(row[2], 0)

assert address('csr_register', 'ctrl_scratch') == 0xf0000004
assert address('csr_base', 'uart') == 0xf0001000
assert address('memory_region', 'main_ram') == 0x40000000
assert address('memory_region', 'plic') == 0xf0c00000
assert address('memory_region', 'clint') == 0xf0010000
dts = sp.check_output(['dtc','-q','-I','dtb','-O','dts',str(reference)], text=True)
assert dts.count('f0000800') == 2
dts = dts.replace('f0000800','f0000000')
assert 'gpio@f0002800' in dts
dts = dts.split('gpio@f0002800')[0] + dts.split('gpio@f0002800')[1].split('};',1)[1]
sp.run(['dtc','-q','-I','dts','-O','dtb','-o','probe.dtb'], input=dts, text=True, check=True)
