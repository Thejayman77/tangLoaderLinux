"""Emit the pinned target's 128-byte write-back L2 in isolation."""
import sys
from migen.fhdl import verilog
from migen.fhdl.simplify import FullMemoryWE
from litex.soc.interconnect import wishbone
m = wishbone.Interface(data_width=32, address_width=32, addressing="word")
s = wishbone.Interface(data_width=128, address_width=32, addressing="word")
cache = FullMemoryWE()(wishbone.Cache(32, m, s, reverse=False))
if "--fixed" in sys.argv:
    sys.path.insert(0, "tools")
    from l2_reset import ResetTags
    ResetTags()(cache)
ports = set()
for prefix, bus in [('m', m), ('s', s)]:
    for name in ('adr', 'dat_r', 'dat_w', 'we', 'cyc', 'stb', 'ack', 'sel', 'cti'):
        sig = getattr(bus, name)
        sig.name_override = prefix+'_'+name
        ports.add(sig)
verilog.convert(cache, ios=ports, name="l2").write(".work/fixed.v" if "--fixed" in sys.argv else ".work/l2.v")
